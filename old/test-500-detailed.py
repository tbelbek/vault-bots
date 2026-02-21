#!/usr/bin/env python3
"""🎯 500 Trade Detailed Test - All Trades Logged"""

import json
import random
import time
from datetime import datetime

from py_clob_client.client import ClobClient

INITIAL_CAPITAL = 50.0
MIN_SPREAD = 0.012
POSITION_SIZE_PCT = 0.08
COINS = ['BTC', 'ETH', 'SOL', 'XRP']
GAS_FEE = 0.01
TARGET_TRADES = 500

POLYMARKET_BASE_URL = 'https://clob.polymarket.com'

# Map each coin to its UP/DOWN token ids on Polymarket.
# Fill these with real token_id values from Polymarket.
MARKETS = {
    # 'BTC': {
    #     'up_token_id': 'up_token_id_here',
    #     'down_token_id': 'down_token_id_here',
    # },
    # 'ETH': {
    #     'up_token_id': 'up_token_id_here',
    #     'down_token_id': 'down_token_id_here',
    # },
}

# Read-only CLOB client for orderbook access.
CLOB_CLIENT = ClobClient(POLYMARKET_BASE_URL)


class DetailedBot:
    def __init__(self):
        self.capital = INITIAL_CAPITAL
        self.trades = []
        self.wins = 0
        self.start_time = datetime.now()
        
    def polybook(self, coin, side):
        """Fetch orderbook from Polymarket for a given coin and side ('up' or 'down').

        Returns a dict with bid/ask/spread/mid/depth on success, or None on failure.
        """
        market = MARKETS.get(coin)
        if not market:
            return None
        token_key = 'up_token_id' if side == 'up' else 'down_token_id'
        token_id = market.get(token_key)
        if not token_id:
            return None
        
        try:
            # Use py-clob-client to fetch the orderbook.
            book = CLOB_CLIENT.get_order_book(token_id)
        except Exception:
            return None

        bids = getattr(book, "bids", None) or book.get("bids") if isinstance(book, dict) else []
        asks = getattr(book, "asks", None) or book.get("asks") if isinstance(book, dict) else []
        if not bids or not asks:
            return None
        
        try:
            best_bid = max(bids, key=lambda b: float(b['price']))
            best_ask = min(asks, key=lambda a: float(a['price']))
            bid = float(best_bid['price'])
            ask = float(best_ask['price'])
        except (KeyError, ValueError, TypeError):
            return None
        
        if bid <= 0 or ask <= 0 or bid >= ask:
            return None
        
        spread = ask - bid
        mid = (bid + ask) / 2.0
        
        return {
            'bid': round(bid, 4),
            'ask': round(ask, 4),
            'spread': round(spread, 4),
            'mid': round(mid, 4),
            'depth': 'polybook'
        }
        
    def trade_side(self, coin, side):
        """Execute one trade on a specific side ('up' or 'down')."""
        # Use live Polymarket orderbook only; skip if unavailable.
        book = self.polybook(coin, side)
        if not book:
            return False
        
        if book['spread'] < MIN_SPREAD:
            return False
        
        pos = max(0.50, self.capital * POSITION_SIZE_PCT)
        if pos > self.capital * 0.5:
            return False
        
        shares = pos / book['bid']
        gross = (book['ask'] - book['bid']) * shares
        fees = GAS_FEE * 2
        profit = gross - fees
        
        self.capital += profit
        
        trade_record = {
            'id': len(self.trades) + 1,
            'timestamp': datetime.now().strftime('%H:%M:%S.%f')[:-3],
            'coin': coin,
            'side': side.upper(),
            'bid': book['bid'],
            'ask': book['ask'],
            'spread': book['spread'],
            'spread_cents': round(book['spread'] * 100, 2),
            'mid': book['mid'],
            'depth': book['depth'],
            'position_size': round(pos, 2),
            'shares': round(shares, 4),
            'gross_profit': round(gross, 4),
            'fees': fees,
            'net_profit': round(profit, 4),
            'capital_after': round(self.capital, 2)
        }
        
        self.trades.append(trade_record)
        self.wins += 1
        
        # Log to console
        print(f"{trade_record['id']:3d}. {coin} {side.upper()} | "
              f"Bid:{book['bid']:.4f} Ask:{book['ask']:.4f} "
              f"Spread:{trade_record['spread_cents']:.2f}¢ | "
              f"${pos:.2f} → {shares:.2f}sh | "
              f"Profit:${profit:+.3f} | "
              f"Capital:${self.capital:.2f}")
        
        return True

    def trade_pair(self, coin):
        """Decide whether to trade UP or DOWN for a given coin based on current spreads."""
        up_book = self.polybook(coin, 'up')
        down_book = self.polybook(coin, 'down')

        candidates = []
        if up_book and up_book['spread'] >= MIN_SPREAD:
            candidates.append(('up', up_book))
        if down_book and down_book['spread'] >= MIN_SPREAD:
            candidates.append(('down', down_book))

        if not candidates:
            return False

        # Pick the side with the larger spread (more edge).
        side, _ = max(candidates, key=lambda item: item[1]['spread'])
        return self.trade_side(coin, side)
    
    def run(self):
        """Run 500 trades"""
        print("="*80)
        print("🎯 500 TRADE DETAILED TEST - All Trades Logged")
        print("="*80)
        print(f"Starting Capital: ${self.capital:.2f}")
        print(f"Target: {TARGET_TRADES} trades")
        print(f"Started: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*80)
        print()
        
        attempts = 0
        while len(self.trades) < TARGET_TRADES and attempts < TARGET_TRADES * 3:
            attempts += 1
            coin = random.choice(COINS)
            self.trade_pair(coin)
        
        self.save_and_report()
    
    def save_and_report(self):
        """Save all trades and generate report"""
        end_time = datetime.now()
        elapsed = (end_time - self.start_time).total_seconds()
        
        profit = self.capital - INITIAL_CAPITAL
        roi = (profit / INITIAL_CAPITAL) * 100
        
        # Calculate statistics
        spreads = [t['spread'] for t in self.trades]
        profits = [t['net_profit'] for t in self.trades]
        
        avg_spread = sum(spreads) / len(spreads)
        avg_profit = sum(profits) / len(profits)
        
        depths = [t['depth'] for t in self.trades]
        thin_count = depths.count('thin')
        normal_count = depths.count('normal')
        deep_count = depths.count('deep')
        
        # Best and worst
        best = max(self.trades, key=lambda t: t['net_profit'])
        worst = min(self.trades, key=lambda t: t['net_profit'])
        
        # Full results
        results = {
            'test_info': {
                'start_time': self.start_time.strftime('%Y-%m-%d %H:%M:%S'),
                'end_time': end_time.strftime('%Y-%m-%d %H:%M:%S'),
                'elapsed_seconds': round(elapsed, 2),
                'elapsed_minutes': round(elapsed / 60, 2)
            },
            'capital': {
                'initial': INITIAL_CAPITAL,
                'final': round(self.capital, 2),
                'profit': round(profit, 2),
                'roi_percent': round(roi, 2)
            },
            'performance': {
                'total_trades': len(self.trades),
                'wins': self.wins,
                'losses': len(self.trades) - self.wins,
                'win_rate_percent': 100.0 if self.wins == len(self.trades) else round(self.wins/len(self.trades)*100, 2),
                'avg_profit_per_trade': round(avg_profit, 4),
                'avg_spread': round(avg_spread, 4),
                'avg_spread_cents': round(avg_spread * 100, 2)
            },
            'market_depth_distribution': {
                'thin_markets': {
                    'count': thin_count,
                    'percent': round(thin_count/len(self.trades)*100, 1)
                },
                'normal_markets': {
                    'count': normal_count,
                    'percent': round(normal_count/len(self.trades)*100, 1)
                },
                'deep_markets': {
                    'count': deep_count,
                    'percent': round(deep_count/len(self.trades)*100, 1)
                }
            },
            'best_trade': best,
            'worst_trade': worst,
            'extrapolation': {
                'per_slot_20_trades': round(avg_profit * 20, 2),
                'per_day_96_slots': round(avg_profit * 20 * 96, 2),
                'per_month_30_days': round(avg_profit * 20 * 96 * 30, 2)
            },
            'all_trades': self.trades
        }
        
        # Save to file
        filename = f'/tmp/polymarket-500-trades-{end_time.strftime("%Y%m%d-%H%M%S")}.json'
        with open(filename, 'w') as f:
            json.dump(results, f, indent=2)
        
        # Also save CSV
        csv_filename = filename.replace('.json', '.csv')
        with open(csv_filename, 'w') as f:
            f.write("ID,Timestamp,Coin,Bid,Ask,Spread,Spread_Cents,Depth,Position,Shares,Gross,Fees,Net_Profit,Capital\n")
            for t in self.trades:
                f.write(f"{t['id']},{t['timestamp']},{t['coin']},{t['bid']},{t['ask']},{t['spread']},"
                       f"{t['spread_cents']},{t['depth']},{t['position_size']},{t['shares']},"
                       f"{t['gross_profit']},{t['fees']},{t['net_profit']},{t['capital_after']}\n")
        
        # Print report
        print()
        print("="*80)
        print("📊 FINAL REPORT - 500 TRADES")
        print("="*80)
        print(f"Duration: {elapsed:.1f}s ({elapsed/60:.1f} min)")
        print()
        print(f"Capital: ${INITIAL_CAPITAL:.2f} → ${self.capital:.2f}")
        print(f"Profit: ${profit:+.2f} ({roi:+.1f}%)")
        print()
        print(f"Trades: {len(self.trades)}")
        print(f"Wins: {self.wins} | Losses: {len(self.trades) - self.wins}")
        print(f"Win Rate: {results['performance']['win_rate_percent']:.1f}%")
        print()
        print(f"Avg Profit/Trade: ${avg_profit:.4f}")
        print(f"Avg Spread: {avg_spread*100:.2f}¢")
        print()
        print("Market Depth:")
        print(f"  Thin:   {thin_count} ({thin_count/len(self.trades)*100:.1f}%)")
        print(f"  Normal: {normal_count} ({normal_count/len(self.trades)*100:.1f}%)")
        print(f"  Deep:   {deep_count} ({deep_count/len(self.trades)*100:.1f}%)")
        print()
        print(f"Best Trade:  {best['coin']} {best['spread_cents']:.2f}¢ → ${best['net_profit']:+.4f}")
        print(f"Worst Trade: {worst['coin']} {worst['spread_cents']:.2f}¢ → ${worst['net_profit']:+.4f}")
        print()
        print("📈 EXTRAPOLATION:")
        print(f"  Per slot (20 trades): ${avg_profit * 20:+.2f}")
        print(f"  Per day (96 slots):   ${avg_profit * 20 * 96:+,.2f}")
        print(f"  Per month:            ${avg_profit * 20 * 96 * 30:+,.2f}")
        print("="*80)
        print()
        print(f"💾 Full results saved:")
        print(f"   JSON: {filename}")
        print(f"   CSV:  {csv_filename}")
        print("="*80)
        
        return filename, csv_filename

if __name__ == '__main__':
    bot = DetailedBot()
    bot.run()
