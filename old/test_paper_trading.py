#!/usr/bin/env python3
"""
Quick test script to verify paper trading setup
Tests a few trades to ensure everything is working
"""

import json
from paper_trading import PaperTradingBot, MARKETS_FILE

def test_setup():
    """Test that everything is set up correctly"""
    print("🧪 Testing Paper Trading Setup")
    print("=" * 60)

    # Test 1: Check if markets file exists
    print("\n1. Checking markets file...")
    try:
        with open(MARKETS_FILE, 'r') as f:
            lines = [line for line in f if line.strip()]
            print(f"   ✓ Found {len(lines)} markets in file")
    except FileNotFoundError:
        print(f"   ✗ Markets file not found: {MARKETS_FILE}")
        return False

    # Test 2: Check if we can parse markets
    print("\n2. Testing market parsing...")
    try:
        bot = PaperTradingBot()
        print(f"   ✓ Successfully loaded {len(bot.markets)} markets")
        if bot.markets:
            sample = bot.markets[0]
            print(f"   Sample market: {sample.coin} - {sample.question[:50]}...")
    except Exception as e:
        print(f"   ✗ Error parsing markets: {e}")
        return False

    # Test 3: Try fetching an orderbook
    print("\n3. Testing orderbook fetch...")
    try:
        sample_market = bot.markets[0]
        print(f"   Fetching orderbook for {sample_market.coin} UP token...")
        book = bot.get_orderbook(sample_market.up_token_id, 'up')
        if book:
            print(f"   ✓ Orderbook fetched successfully")
            print(f"   Bid: ${book.bid:.4f}, Ask: ${book.ask:.4f}, Spread: {book.spread*100:.2f}¢")
        else:
            print(f"   ⚠️ Could not fetch orderbook (market may be inactive)")
            print(f"   This is normal if the market hasn't started yet")
    except Exception as e:
        print(f"   ✗ Error fetching orderbook: {e}")
        return False

    # Test 4: Test finding opportunities
    print("\n4. Testing opportunity scanner...")
    try:
        print(f"   Scanning markets for trading opportunities...")
        opportunity = bot.find_best_opportunity()
        if opportunity:
            market, book = opportunity
            print(f"   ✓ Found opportunity: {market.coin} {book.side.upper()}")
            print(f"   Spread: {book.spread*100:.2f}¢, Bid: ${book.bid:.4f}, Ask: ${book.ask:.4f}")
        else:
            print(f"   ⚠️ No opportunities found at the moment")
            print(f"   This is normal if markets aren't active or spreads are too tight")
    except Exception as e:
        print(f"   ✗ Error scanning: {e}")
        return False

    print("\n" + "=" * 60)
    print("✅ All tests passed! Ready for paper trading.")
    print("\nTo run the full paper trading simulation:")
    print("  python paper_trading.py")
    print("\nOr for a quick 10-trade test:")
    print("  python test_paper_trading.py --quick")
    print("=" * 60)

    return True

def quick_test():
    """Run a quick 10-trade test"""
    print("🚀 Running Quick 10-Trade Test")
    print("=" * 60)
    print()

    from paper_trading import TARGET_TRADES
    import paper_trading

    # Temporarily reduce target
    original_target = paper_trading.TARGET_TRADES
    paper_trading.TARGET_TRADES = 10

    bot = PaperTradingBot()
    bot.run()

    # Restore original
    paper_trading.TARGET_TRADES = original_target

if __name__ == '__main__':
    import sys

    if '--quick' in sys.argv:
        quick_test()
    else:
        test_setup()
