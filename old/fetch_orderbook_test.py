#!/usr/bin/env python3
"""
Test script to fetch and display raw orderbook data from Polymarket
Shows exactly what data is being retrieved from the API
"""

import json
import sys
from py_clob_client.client import ClobClient

POLYMARKET_BASE_URL = 'https://clob.polymarket.com'
MARKETS_FILE = 'c:/personal/polybot/polymarket-public-crypto-markets-regex-log-next4hrs.jsonl'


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


def fetch_and_display_orderbook(client, token_id, side, question):
    """Fetch and display detailed orderbook information"""
    print("=" * 100)
    print(f"📡 FETCHING ORDERBOOK FROM POLYMARKET")
    print("=" * 100)
    print(f"Market: {question}")
    print(f"Side: {side.upper()}")
    print(f"Token ID: {token_id}")
    print()
    print("Making API call to Polymarket CLOB...")
    print()

    try:
        # Make API call
        book = client.get_order_book(token_id)

        print("✅ SUCCESS - Data received from Polymarket!")
        print()
        print("-" * 100)
        print("RAW ORDERBOOK DATA:")
        print("-" * 100)

        # Display metadata
        print(f"Market ID: {book.market if hasattr(book, 'market') else 'N/A'}")
        print(f"Asset ID: {book.asset_id if hasattr(book, 'asset_id') else 'N/A'}")
        print(f"Timestamp: {book.timestamp if hasattr(book, 'timestamp') else 'N/A'}")
        print(f"Last Trade Price: {book.last_trade_price if hasattr(book, 'last_trade_price') else 'N/A'}")
        print(f"Min Order Size: {book.min_order_size if hasattr(book, 'min_order_size') else 'N/A'}")
        print(f"Tick Size: {book.tick_size if hasattr(book, 'tick_size') else 'N/A'}")
        print()

        # Display bids
        if book.bids:
            print(f"📊 BIDS (Buy Orders) - Total: {len(book.bids)}")
            print("-" * 100)
            print(f"{'#':<5} {'Price':<12} {'Size':<15} {'Total Value':<15}")
            print("-" * 100)

            sorted_bids = sorted(book.bids, key=lambda b: float(b.price), reverse=True)
            for i, bid in enumerate(sorted_bids[:10], 1):  # Show top 10
                price = float(bid.price)
                size = float(bid.size)
                value = price * size
                print(f"{i:<5} ${price:<11.4f} {size:<15.2f} ${value:<14.2f}")

            if len(sorted_bids) > 10:
                print(f"... and {len(sorted_bids) - 10} more bids")

            # Best bid
            best_bid = sorted_bids[0]
            print()
            print(f"🔵 BEST BID (Highest buy price): ${float(best_bid.price):.4f} x {float(best_bid.size):.2f} shares")
        else:
            print("⚠️ NO BIDS - No buy orders available")

        print()

        # Display asks
        if book.asks:
            print(f"📊 ASKS (Sell Orders) - Total: {len(book.asks)}")
            print("-" * 100)
            print(f"{'#':<5} {'Price':<12} {'Size':<15} {'Total Value':<15}")
            print("-" * 100)

            sorted_asks = sorted(book.asks, key=lambda a: float(a.price))
            for i, ask in enumerate(sorted_asks[:10], 1):  # Show top 10
                price = float(ask.price)
                size = float(ask.size)
                value = price * size
                print(f"{i:<5} ${price:<11.4f} {size:<15.2f} ${value:<14.2f}")

            if len(sorted_asks) > 10:
                print(f"... and {len(sorted_asks) - 10} more asks")

            # Best ask
            best_ask = sorted_asks[0]
            print()
            print(f"🔴 BEST ASK (Lowest sell price): ${float(best_ask.price):.4f} x {float(best_ask.size):.2f} shares")
        else:
            print("⚠️ NO ASKS - No sell orders available")

        print()

        # Calculate spread if both sides exist
        if book.bids and book.asks:
            best_bid = max(book.bids, key=lambda b: float(b.price))
            best_ask = min(book.asks, key=lambda a: float(a.price))

            bid_price = float(best_bid.price)
            ask_price = float(best_ask.price)
            spread = ask_price - bid_price
            spread_cents = spread * 100
            mid = (bid_price + ask_price) / 2.0

            print("=" * 100)
            print("📈 TRADING OPPORTUNITY ANALYSIS")
            print("=" * 100)
            print(f"Best Bid (Buy at):   ${bid_price:.4f}")
            print(f"Best Ask (Sell at):  ${ask_price:.4f}")
            print(f"Spread:              ${spread:.4f} ({spread_cents:.2f}¢)")
            print(f"Mid Price:           ${mid:.4f}")
            print()

            if spread_cents >= 1.2:
                print(f"✅ TRADEABLE - Spread {spread_cents:.2f}¢ meets minimum 1.2¢ requirement")
                print()
                print("Simulated Trade (8% of $50 capital = $4.00 position):")
                shares = 4.00 / bid_price
                gross = spread * shares
                fees = 0.02  # $0.01 per side
                net = gross - fees
                print(f"  Buy {shares:.4f} shares at ${bid_price:.4f} = ${shares * bid_price:.2f}")
                print(f"  Sell {shares:.4f} shares at ${ask_price:.4f} = ${shares * ask_price:.2f}")
                print(f"  Gross Profit: ${gross:.4f}")
                print(f"  Fees: ${fees:.2f}")
                print(f"  Net Profit: ${net:+.4f}")
            else:
                print(f"❌ NOT TRADEABLE - Spread {spread_cents:.2f}¢ below minimum 1.2¢ requirement")

        print()
        print("=" * 100)
        print("✅ This is REAL LIVE DATA from Polymarket's orderbook!")
        print("=" * 100)

    except Exception as e:
        print(f"❌ ERROR fetching orderbook: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()


def main():
    print()
    print("🧪 POLYMARKET ORDERBOOK FETCH TEST")
    print("=" * 100)
    print("This script fetches REAL orderbook data from Polymarket")
    print("=" * 100)
    print()

    # Load markets
    print("Loading markets...")
    markets = load_markets()
    print(f"✓ Loaded {len(markets)} markets")
    print()

    # Let user choose a market
    if len(sys.argv) > 1:
        coin_filter = sys.argv[1].lower()
        filtered = [m for m in markets if m['coin'].lower() == coin_filter]
        if filtered:
            markets = filtered
            print(f"Filtered to {len(markets)} {coin_filter.upper()} markets")
        else:
            print(f"No markets found for {coin_filter}")
            return

    # Show first few markets
    print("Available markets:")
    for i, m in enumerate(markets[:5], 1):
        print(f"{i}. {m['coin']:8s} - {m['question']}")

    if len(markets) > 5:
        print(f"... and {len(markets) - 5} more")

    print()
    choice = input(f"Choose market (1-{min(5, len(markets))}) or press Enter for first: ").strip()

    if choice:
        try:
            idx = int(choice) - 1
            if idx < 0 or idx >= len(markets):
                idx = 0
        except:
            idx = 0
    else:
        idx = 0

    market = markets[idx]

    print()
    print(f"Selected: {market['coin']} - {market['question']}")
    print(f"Market window: {market['market_start']} to {market['market_end']}")
    print()

    side = input("Fetch UP or DOWN orderbook? (up/down, default: up): ").strip().lower()
    if side not in ['up', 'down']:
        side = 'up'

    token_id = market['up_token_id'] if side == 'up' else market['down_token_id']

    # Connect and fetch
    print()
    print(f"Connecting to Polymarket at {POLYMARKET_BASE_URL}...")
    client = ClobClient(POLYMARKET_BASE_URL)
    print("✓ Connected")
    print()

    # Fetch and display
    fetch_and_display_orderbook(client, token_id, side, market['question'])

    print()
    print("Want to see the raw JSON response? (y/n): ", end='')
    if input().strip().lower() == 'y':
        print()
        print("RAW JSON RESPONSE:")
        print("=" * 100)
        book = client.get_order_book(token_id)
        if hasattr(book, '__dict__'):
            print(json.dumps(book.__dict__, indent=2, default=str))
        else:
            print(book)
        print("=" * 100)


if __name__ == '__main__':
    main()
