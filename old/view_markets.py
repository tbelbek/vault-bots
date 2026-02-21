#!/usr/bin/env python3
"""
Market Viewer - Check current orderbook status for all markets
"""

import json
import sys
from datetime import datetime
from py_clob_client.client import ClobClient

MARKETS_FILE = 'c:/personal/polybot/polymarket-public-crypto-markets-regex-log-next4hrs.jsonl'
POLYMARKET_BASE_URL = 'https://clob.polymarket.com'


def load_markets():
    """Load markets from JSONL file"""
    markets = []
    with open(MARKETS_FILE, 'r') as f:
        for line in f:
            if line.strip():
                data = json.loads(line)
                token_ids = json.loads(data['clobTokenIds'])
                markets.append({
                    'question': data['question'],
                    'coin': data['coin'],
                    'condition_id': data['condition_id'],
                    'up_token_id': token_ids[0],
                    'down_token_id': token_ids[1],
                    'market_start': data['market_start_et'],
                    'market_end': data['market_end_et']
                })
    return markets


def check_orderbook(client, token_id):
    """Check orderbook for a token"""
    try:
        book = client.get_order_book(token_id)

        if not book.bids or not book.asks:
            return None

        best_bid = max(book.bids, key=lambda b: float(b.price))
        best_ask = min(book.asks, key=lambda a: float(a.price))

        bid_price = float(best_bid.price)
        ask_price = float(best_ask.price)

        if bid_price <= 0 or ask_price <= 0 or bid_price >= ask_price:
            return None

        spread = ask_price - bid_price

        return {
            'bid': bid_price,
            'ask': ask_price,
            'spread': spread,
            'spread_cents': spread * 100
        }
    except:
        return None


def view_all_markets():
    """View status of all markets"""
    print("=" * 100)
    print("📊 POLYMARKET CRYPTO MARKETS - CURRENT STATUS")
    print("=" * 100)
    print()

    markets = load_markets()
    client = ClobClient(POLYMARKET_BASE_URL)

    print(f"Total markets loaded: {len(markets)}")
    print(f"Checking orderbooks... (this may take a moment)\n")

    active_count = 0
    coin_stats = {}

    for i, market in enumerate(markets, 1):
        coin = market['coin']

        # Check both UP and DOWN
        up_book = check_orderbook(client, market['up_token_id'])
        down_book = check_orderbook(client, market['down_token_id'])

        if up_book or down_book:
            active_count += 1
            coin_stats[coin] = coin_stats.get(coin, 0) + 1

            print(f"{i:3d}. {coin:8s} | {market['question'][:50]:<50s}")
            print(f"     Start: {market['market_start']} | End: {market['market_end']}")

            if up_book:
                print(f"     UP   | Bid: ${up_book['bid']:.4f} | Ask: ${up_book['ask']:.4f} | "
                      f"Spread: {up_book['spread_cents']:5.2f}¢")
            else:
                print(f"     UP   | No liquidity")

            if down_book:
                print(f"     DOWN | Bid: ${down_book['bid']:.4f} | Ask: ${down_book['ask']:.4f} | "
                      f"Spread: {down_book['spread_cents']:5.2f}¢")
            else:
                print(f"     DOWN | No liquidity")

            print()

    print("=" * 100)
    print(f"📈 SUMMARY")
    print("=" * 100)
    print(f"Total markets: {len(markets)}")
    print(f"Active markets (with liquidity): {active_count}")
    print()
    print("Active markets by coin:")
    for coin, count in sorted(coin_stats.items()):
        print(f"  {coin:8s}: {count} markets")
    print("=" * 100)


def view_coin_markets(coin_filter):
    """View markets for a specific coin"""
    print("=" * 100)
    print(f"📊 {coin_filter.upper()} MARKETS - CURRENT STATUS")
    print("=" * 100)
    print()

    markets = load_markets()
    client = ClobClient(POLYMARKET_BASE_URL)

    # Filter by coin
    filtered = [m for m in markets if m['coin'].lower() == coin_filter.lower()]

    if not filtered:
        print(f"No markets found for {coin_filter}")
        return

    print(f"Found {len(filtered)} {coin_filter} markets\n")

    for i, market in enumerate(filtered, 1):
        up_book = check_orderbook(client, market['up_token_id'])
        down_book = check_orderbook(client, market['down_token_id'])

        status = "🟢 ACTIVE" if (up_book or down_book) else "⚪ INACTIVE"

        print(f"{status} | {market['question']}")
        print(f"        Start: {market['market_start']} | End: {market['market_end']}")

        if up_book:
            print(f"        UP   | Bid: ${up_book['bid']:.4f} | Ask: ${up_book['ask']:.4f} | "
                  f"Spread: {up_book['spread_cents']:5.2f}¢")
        else:
            print(f"        UP   | No liquidity")

        if down_book:
            print(f"        DOWN | Bid: ${down_book['bid']:.4f} | Ask: ${down_book['ask']:.4f} | "
                  f"Spread: {down_book['spread_cents']:5.2f}¢")
        else:
            print(f"        DOWN | No liquidity")

        # Show best opportunity
        if up_book and down_book:
            if up_book['spread'] > down_book['spread']:
                print(f"        ⭐ BEST: UP side ({up_book['spread_cents']:.2f}¢ spread)")
            else:
                print(f"        ⭐ BEST: DOWN side ({down_book['spread_cents']:.2f}¢ spread)")
        elif up_book:
            print(f"        ⭐ BEST: UP side ({up_book['spread_cents']:.2f}¢ spread)")
        elif down_book:
            print(f"        ⭐ BEST: DOWN side ({down_book['spread_cents']:.2f}¢ spread)")

        print()

    print("=" * 100)


def main():
    if len(sys.argv) > 1:
        coin = sys.argv[1]
        view_coin_markets(coin)
    else:
        print("\nUsage:")
        print("  python view_markets.py           # View all markets")
        print("  python view_markets.py bitcoin   # View Bitcoin markets only")
        print("  python view_markets.py ethereum  # View Ethereum markets only")
        print()

        choice = input("View all markets? (y/n): ").lower()
        if choice == 'y':
            view_all_markets()
        else:
            print("Cancelled.")


if __name__ == '__main__':
    main()
