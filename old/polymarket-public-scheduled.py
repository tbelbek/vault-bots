#!/usr/bin/env python3
"""Scheduled Polymarket market fetcher.

Fetches 4 hours ahead for coverage, but only outputs next 2 timespans (30 min).
Runs every hour, discards expired markets.
"""

import json
import os
import time
from typing import List, Set
from datetime import datetime, timedelta
import pytz

from py_clob_client.client import ClobClient
from py_clob_client.exceptions import PolyApiException


CURSOR_CACHE_PATH = "polymarket_markets_cursors.json"
ACTIVE_MARKETS_FILE = "polymarket-public-crypto-markets-regex-log-next4hrs.jsonl"

# Configuration
FETCH_WINDOW_HOURS = 4  # Fetch 4 hours ahead
USE_NEXT_SLOTS = 2  # Only output next 2 timespans (30 minutes)
SLOT_MINUTES = 15  # 15-minute slots
RUN_INTERVAL_SECONDS = 3600  # Run every 1 hour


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


def filter_expired_markets(input_file: str, output_file: str) -> int:
    """
    Read input file, remove expired markets, write to output.
    Returns number of active markets remaining.
    """
    try:
        tz_et = pytz.timezone("America/New_York")
    except Exception:
        tz_et = None

    if not os.path.exists(input_file):
        return 0

    dt_now_utc = datetime.utcnow()
    dt_now = dt_now_utc
    if tz_et:
        try:
            dt_now = pytz.utc.localize(dt_now_utc).astimezone(tz_et)
        except Exception:
            pass

    active_markets = []

    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue

            try:
                market = json.loads(line)
                market_end_str = market.get('market_end_et')
                if not market_end_str:
                    continue

                # Parse market end time
                market_end = datetime.fromisoformat(market_end_str)

                # Check if market is still active
                if market_end > dt_now:
                    active_markets.append(market)

            except Exception:
                continue

    # Write active markets back
    with open(output_file, 'w', encoding='utf-8') as f:
        for market in active_markets:
            f.write(json.dumps(market) + '\n')

    return len(active_markets)


def fetch_markets() -> int:
    """
    Fetch markets for next 4 hours, but only output next 2 timespans (30 min).
    Returns number of markets found.
    """
    client = ClobClient(
        host="https://clob.polymarket.com",
        chain_id=137,
    )

    import re

    try:
        tz_et = pytz.timezone("America/New_York")
    except Exception:
        tz_et = None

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

    # Current time
    dt_now_utc = datetime.utcnow()
    dt_now = dt_now_utc
    now_yyyy = dt_now_utc.year
    if tz_et:
        try:
            dt_now = pytz.utc.localize(dt_now_utc).astimezone(tz_et)
        except Exception:
            pass

    # FETCH window: 4 hours ahead
    fetch_window_start = dt_now
    fetch_window_end = dt_now + timedelta(hours=FETCH_WINDOW_HOURS)

    # USE window: Only next 2 timespans (30 minutes)
    use_window_start = dt_now
    use_window_end = dt_now + timedelta(minutes=SLOT_MINUTES * USE_NEXT_SLOTS)

    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]")
    print(f"Fetch window: {fetch_window_start.strftime('%H:%M')} - {fetch_window_end.strftime('%H:%M')} ET")
    print(f"Use window (output): {use_window_start.strftime('%H:%M')} - {use_window_end.strftime('%H:%M')} ET (next {USE_NEXT_SLOTS} slots)")

    # Get or build cursors
    cached_cursors = load_cached_cursors(CURSOR_CACHE_PATH)
    cursors = []

    if cached_cursors:
        print(f"Using {len(cached_cursors)} cached cursors")
        cursors = cached_cursors
    else:
        print("Building cursor cache...")
        next_cursor = "MA=="
        while True:
            try:
                resp = client.get_markets(next_cursor)
            except PolyApiException as e:
                print(f"Stopping cursor build: {e}")
                break

            if not isinstance(resp, dict):
                break
            cursors.append(next_cursor)
            new_cursor = resp.get("next_cursor")
            if not new_cursor or new_cursor == next_cursor:
                break
            next_cursor = new_cursor

        print(f"Built {len(cursors)} cursors")
        save_cached_cursors(CURSOR_CACHE_PATH, cursors)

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

            # Check if within FETCH window
            if fetch_window_start <= dt_end <= fetch_window_end:
                return (dt_start, dt_end)

            return None
        except Exception:
            return None

    # Scan markets (backwards from newest)
    all_seen_condition_ids: Set[str] = set()
    markets_in_use_window = []

    print("Scanning markets...")
    total_scanned = 0
    total_in_fetch_window = 0

    for cursor in reversed(cursors):
        try:
            resp = client.get_markets(cursor)
        except PolyApiException:
            continue

        if not isinstance(resp, dict):
            continue

        markets_page = resp.get("data") or []
        total_scanned += len(markets_page)

        for m in markets_page:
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
            all_seen_condition_ids.add(condition_id)
            total_in_fetch_window += 1

            # Check if in USE window (next 30 minutes)
            if use_window_start <= dt_end <= use_window_end:
                # Get token ids
                tokens = m.get("tokens") or []
                token_ids = [t.get("token_id") for t in tokens if t.get("token_id")]

                record = {
                    "question": question,
                    "coin": coin,
                    "condition_id": condition_id,
                    "clobTokenIds": json.dumps(token_ids),
                    "market_start_et": dt_start.isoformat(),
                    "market_end_et": dt_end.isoformat(),
                }

                markets_in_use_window.append(record)

    # Write markets in USE window to file
    with open(ACTIVE_MARKETS_FILE, 'w', encoding='utf-8') as f:
        for market in markets_in_use_window:
            f.write(json.dumps(market) + '\n')

    print(f"Scanned {total_scanned} markets total")
    print(f"Found {total_in_fetch_window} in 4h fetch window")
    print(f"Outputting {len(markets_in_use_window)} in next {USE_NEXT_SLOTS} timespans (30 min)")
    print(f"Saved to: {ACTIVE_MARKETS_FILE}")

    return len(markets_in_use_window)


def run_scheduled():
    """
    Main loop: run every hour, fetch markets, filter expired
    """
    print("=" * 80)
    print("SCHEDULED POLYMARKET MARKET FETCHER")
    print("=" * 80)
    print(f"Fetch window: {FETCH_WINDOW_HOURS} hours ahead")
    print(f"Output window: Next {USE_NEXT_SLOTS} timespans ({USE_NEXT_SLOTS * SLOT_MINUTES} minutes)")
    print(f"Run interval: Every {RUN_INTERVAL_SECONDS // 60} minutes")
    print(f"Output file: {ACTIVE_MARKETS_FILE}")
    print("=" * 80)
    print()

    run_count = 0

    while True:
        run_count += 1
        print(f"\n{'='*80}")
        print(f"RUN #{run_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*80}")

        # Step 1: Filter out expired markets from existing file
        if run_count > 1:  # Skip on first run (file doesn't exist yet)
            print("\nStep 1: Filtering expired markets...")
            active_count = filter_expired_markets(ACTIVE_MARKETS_FILE, ACTIVE_MARKETS_FILE)
            print(f"Removed expired markets, {active_count} active markets remain")

        # Step 2: Fetch new markets
        print("\nStep 2: Fetching new markets...")
        try:
            new_count = fetch_markets()
            print(f"Success: {new_count} markets ready for trading")
        except Exception as e:
            print(f"Error fetching markets: {e}")

        # Step 3: Wait for next run
        print(f"\nWaiting {RUN_INTERVAL_SECONDS // 60} minutes until next run...")
        print(f"Next run at: {(datetime.now() + timedelta(seconds=RUN_INTERVAL_SECONDS)).strftime('%H:%M:%S')}")
        print("Press Ctrl+C to stop")

        try:
            time.sleep(RUN_INTERVAL_SECONDS)
        except KeyboardInterrupt:
            print("\n\nStopped by user")
            break


def main():
    import sys

    if '--once' in sys.argv:
        # Run once and exit
        print("Running once...")
        filter_expired_markets(ACTIVE_MARKETS_FILE, ACTIVE_MARKETS_FILE)
        fetch_markets()
    else:
        # Run scheduled
        run_scheduled()


if __name__ == "__main__":
    main()
