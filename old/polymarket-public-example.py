#!/usr/bin/env python3
"""Minimal public Polymarket CLOB example using py-clob-client.

Paper-trading friendly: read-only, no signer or credentials needed.
Uses a local JSON cache of cursors so we can scan pages from the end
without rediscoving the entire cursor chain every time.
"""

import json
import os
from typing import List

from py_clob_client.client import ClobClient
from py_clob_client.exceptions import PolyApiException


CURSOR_CACHE_PATH = "polymarket_markets_cursors.json"

# Time window configuration (easy to tweak):
# - WINDOW_HOURS: how many hours ahead to look for markets
# - SLOT_MINUTES: size of each time slot in minutes
WINDOW_HOURS = 4
SLOT_MINUTES = 15


def load_cached_cursors(path: str) -> List[str]:
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        cursors = data.get("cursors")
        if isinstance(cursors, list) and all(isinstance(c, str) for c in cursors):
            return cursors
    except Exception:
        pass
    return []


def save_cached_cursors(path: str, cursors: List[str]) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"cursors": cursors}, f)
    except Exception:
        pass


def main() -> None:
    # No signer or credentials needed (Level 0 client)
    client = ClobClient(
        host="https://clob.polymarket.com",
        chain_id=137,
    )

    import re
    from datetime import datetime, timedelta
    import pytz

    try:
        tz_et = pytz.timezone("America/New_York")
    except Exception:
        tz_et = None

    log_path = "polymarket-public-crypto-markets-regex-log-next4hrs.jsonl"

    # Regex for "<coin> Up or Down - <date_part>"
    market_pattern = re.compile(
        r"^(Bitcoin|Ethereum|Solana|XRP)\s+Up or Down\s*-\s*(.+)$",
        re.IGNORECASE,
    )
    date_range_pattern = re.compile(
        r"""
        (?P<month>\b\w+\b)[ ,]+
        (?P<day>\d{1,2}),?\s*
        (?P<start_time>\d{1,2}:\d{2}\s*[AP]M)
        \s*-\s*
        (?P<end_time>\d{1,2}:\d{2}\s*[AP]M)
        \s*ET
        """,
        re.IGNORECASE | re.VERBOSE,
    )

    # Truncate previous log; entries will be appended as JSON lines.
    with open(log_path, "w", encoding="utf-8"):
        pass

    print("Fetching and filtering markets page by page from end... Progress will be logged to:", log_path)

    all_seen_condition_ids = set()
    total_count = 0
    filtered_count = 0

    # Try to use cached cursors first. We keep a full ordered list of cursors,
    # but when checking, we start from the end (latest page) and walk backwards
    # until we find a valid cursor. From that valid cursor we walk forward,
    # following next_cursor, and rebuild the tail of the cache.
    cached_cursors = load_cached_cursors(CURSOR_CACHE_PATH)
    cursors = []
    # We will always fetch market pages fresh in the backward scan.

    if cached_cursors:
        print(f"Found {len(cached_cursors)} cached cursors. Validating from the end...")
        idx = len(cached_cursors) - 1
        valid_cursor = None
        valid_resp = None

        while idx >= 0:
            cursor = cached_cursors[idx]
            try:
                resp = client.get_markets(cursor)
                if not isinstance(resp, dict):
                    raise RuntimeError("Non-dict response when using cached cursor")
                valid_cursor = cursor
                valid_resp = resp
                print(f"Found valid cursor at index {idx}.")
                break
            except PolyApiException as e:
                print(f"Cursor at index {idx} invalid API response ({e}), stepping back...")
                idx -= 1
            except Exception as e:
                print(f"Cursor at index {idx} unexpected error ({e}), stepping back...")
                idx -= 1

        if valid_cursor is not None:
            # Keep the prefix up to (but not including) the valid cursor index.
            prefix = cached_cursors[:idx]
            new_cursors = list(prefix)

            # Walk forward from the valid cursor following next_cursor,
            # rebuilding the tail and collecting pages for scanning.
            cursor = valid_cursor
            while True:
                new_cursors.append(cursor)
                next_cursor = valid_resp.get("next_cursor")
                if not next_cursor or next_cursor == cursor:
                    break
                cursor = next_cursor
                try:
                    resp = client.get_markets(cursor)
                    valid_resp = resp
                except PolyApiException as e:
                    print(f"Stopping tail rebuild due to API error on cursor '{cursor}': {e}")
                    break

            cursors = new_cursors
            print(f"Rebuilt cursor tail starting from index {idx}. Total cached cursors now: {len(cursors)}.")
            save_cached_cursors(CURSOR_CACHE_PATH, cursors)
        else:
            print("No valid cached cursor found. Will rebuild cursor cache from MA==.")

    if not cursors:
        page_num = 0
        next_cursor = "MA=="
        print("Phase 1: Full traversal from MA== to build initial cursor cache...")
        while True:
            try:
                resp = client.get_markets(next_cursor)
            except PolyApiException as e:
                print(f"Stopping full traversal due to API error on cursor '{next_cursor}': {e}")
                break

            page_num += 1
            if not isinstance(resp, dict):
                print(f"Page {page_num}: response was not a dict, stopping.")
                break
            cursors.append(next_cursor)
            new_cursor = resp.get("next_cursor")
            if not new_cursor or new_cursor == next_cursor:
                break
            next_cursor = new_cursor
        print(f"Built {len(cursors)} cursors/pages for backwards scan. Writing cache to {CURSOR_CACHE_PATH}.")
        save_cached_cursors(CURSOR_CACHE_PATH, cursors)

    # Current time window in ET
    dt_now_utc = datetime.utcnow()
    dt_now = dt_now_utc
    now_yyyy = dt_now_utc.year
    if tz_et:
        try:
            dt_now = pytz.utc.localize(dt_now_utc).astimezone(tz_et)
        except Exception:
            pass
    window_start = dt_now
    window_end = dt_now + timedelta(hours=WINDOW_HOURS)

    # Define SLOT_MINUTES slots over the configured window for each coin.
    slot_minutes = SLOT_MINUTES
    # Start counting from the first *next* 15-minute boundary, discarding the current partial slot.
    from datetime import timedelta as _td  # local alias to avoid confusion below
    _next_base = window_start + _td(minutes=slot_minutes)
    slot_start = _next_base.replace(
        minute=(_next_base.minute // slot_minutes) * slot_minutes,
        second=0,
        microsecond=0,
    )
    COINS = ("Bitcoin", "Ethereum", "Solana", "XRP")
    total_seconds = (window_end - slot_start).total_seconds()
    num_slots = int(total_seconds // (slot_minutes * 60)) + 1
    coverage = {c: [False] * num_slots for c in COINS}
    remaining_slots = num_slots * len(COINS)

    def parse_and_check_date(date_str):
        m = date_range_pattern.search(date_str)
        if not m:
            return None
        try:
            month_s, day_s = m.group("month"), m.group("day")
            stime_s, etime_s = m.group("start_time"), m.group("end_time")
            year = now_yyyy
            # Start time
            try:
                dt_start_naive = datetime.strptime(f"{month_s} {day_s} {year} {stime_s}", "%B %d %Y %I:%M%p")
            except Exception:
                try:
                    dt_start_naive = datetime.strptime(f"{month_s} {day_s} {year} {stime_s}", "%b %d %Y %I:%M%p")
                except Exception:
                    return None
            if tz_et:
                dt_start = tz_et.localize(dt_start_naive)
            else:
                dt_start = dt_start_naive
            # End time
            try:
                dt_end_naive = datetime.strptime(f"{month_s} {day_s} {year} {etime_s}", "%B %d %Y %I:%M%p")
            except Exception:
                try:
                    dt_end_naive = datetime.strptime(f"{month_s} {day_s} {year} {etime_s}", "%b %d %Y %I:%M%p")
                except Exception:
                    return None
            if tz_et:
                dt_end = tz_et.localize(dt_end_naive)
            else:
                dt_end = dt_end_naive
            if dt_end < dt_start:
                dt_end += timedelta(days=1)
            # Check if within window
            if tz_et:
                if window_start <= dt_end <= window_end:
                    return (dt_start, dt_end)
            else:
                if window_start <= dt_end <= window_end:
                    return (dt_start, dt_end)
            return None
        except Exception:
            return None

    print("Phase 2: Backward scan (newest to oldest)...")
    # 2. Go backwards (page by page from the end) using all known cursors
    done = False
    for rev_page_idx, cursor in enumerate(reversed(cursors)):
        if done:
            break
        page_num = len(cursors) - rev_page_idx
        try:
            resp = client.get_markets(cursor)
        except PolyApiException as e:
            print(f"Stopping backward scan due to API error on cursor '{cursor}': {e}")
            break
        if not isinstance(resp, dict):
            print(f"Page {page_num}: response was not a dict during backward scan, stopping.")
            break
        markets_page = resp.get("data") or []
        print(f"Page {page_num:3d} (reverse idx {rev_page_idx}) : {len(markets_page)} markets processed.")
        found_in_page = 0
        for m in markets_page:
            total_count += 1
            question = m.get("question") or m.get("title") or ""
            match = market_pattern.match(question.strip())
            if not match:
                continue

            coin, date_part = match.group(1), match.group(2)
            if not date_part.strip():
                continue

            condition_id = m.get("condition_id") or m.get("conditionId")
            if condition_id in all_seen_condition_ids:
                continue

            time_info = parse_and_check_date(date_part)
            if time_info is None:
                continue

            dt_start, dt_end = time_info
            # Only consider markets whose end is within our 4h window
            if not (slot_start <= dt_end <= window_end):
                continue

            all_seen_condition_ids.add(condition_id)

            # Derive token ids directly from CLOB market tokens.
            tokens = m.get("tokens") or []
            token_ids = [t.get("token_id") for t in tokens if t.get("token_id")]
            clob_token_ids_str = json.dumps(token_ids)

            record = {
                "question": question,
                "coin": coin,
                "condition_id": condition_id,
                "clobTokenIds": clob_token_ids_str,
                "market_start_et": dt_start.isoformat(),
                "market_end_et": dt_end.isoformat(),
            }
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")

            # Mark coverage for this coin and 15-minute slot.
            if coin in COINS:
                slot_index = int((dt_end - slot_start).total_seconds() // (slot_minutes * 60))
                if 0 <= slot_index < num_slots and not coverage[coin][slot_index]:
                    coverage[coin][slot_index] = True
                    remaining_slots -= 1
                    if remaining_slots <= 0:
                        done = True
                        print("All 15-minute slots for all coins are covered in the next 4 hours. Stopping scan.")
                        found_in_page += 1
                        break

            filtered_count += 1
            found_in_page += 1
        print(f"  Matched {found_in_page} regex markets ending in next 4h in this page (cumulative: {filtered_count})")

    print(f"\nDone. Scanned {total_count} markets, logged {filtered_count} regex/date-matched markets ending in next 4h to {log_path}")

    # Debug: log filled 15-minute slots per coin so coverage logic is transparent.
    print("\n15-minute slot coverage (ET):")
    print(f"- Total slots per coin: {num_slots}")
    print(f"- Total slots overall (coins * slots): {num_slots * len(COINS)}")
    for coin in COINS:
        filled_indices = [i for i, filled in enumerate(coverage[coin]) if filled]
        print(f"- {coin}: {len(filled_indices)} slots filled")
        for idx in filled_indices:
            slot_start_time = slot_start + timedelta(minutes=slot_minutes * idx)
            slot_end_time = slot_start_time + timedelta(minutes=slot_minutes)
            print(f"  slot {idx:2d}: {slot_start_time.isoformat()} -> {slot_end_time.isoformat()}")

    
if __name__ == "__main__":
    main()

