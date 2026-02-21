#!/usr/bin/env python3
"""
Paper Trading - Simulates real_trading_bot logic with live orderbooks.
Aligned with real_trading_bot.py (source of truth). Same constants, flow, and position management.
"""

import json
import time
import random
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List

from py_clob_client.client import ClobClient

from trading_common import (
    MAX_TRADES,
    MAX_CAPITAL_LOSS,
    POSITION_SIZE_USD,
    MIN_SPREAD,
    MIN_ORDER_SIZE,
    POLYMARKET_BASE_URL,
    MARKETS_FILE,
    MAX_WAIT_TIME,
    AGGRESSION,
    CLOSE_PROFIT_THRESHOLD,
    MAX_POSITION_HOLD_TIME,
    CHECK_POSITIONS_EVERY,
    Market,
    load_markets,
    is_market_active,
)

# Paper-only
INITIAL_CAPITAL = 33.0
SIMULATE_SELL_FILL_PROBABILITY = 0.7  # Simulate sell not filling 30% of the time

# Logging
file_handler = logging.FileHandler(
    'c:/personal/polybot/paper_trading.log',
    encoding='utf-8'
)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.addHandler(file_handler)
logger.addHandler(console_handler)


class PaperTradingBot:
    """Simulates real_trading_bot using same strategy and constants."""

    def __init__(self, auto_fetch_markets=True):
        self.capital = INITIAL_CAPITAL
        self.trades = []
        self.open_positions = []
        self.starting_balance = INITIAL_CAPITAL
        self.start_time = datetime.now()

        logger.info("[PAPER] Initializing - same logic as real_trading_bot")
        self.client = ClobClient(host=POLYMARKET_BASE_URL, chain_id=137)

        if auto_fetch_markets:
            self._fetch_fresh_markets()

        self.markets = self._load_markets()
        logger.info(f"[PAPER] Loaded {len(self.markets)} markets")

    def _fetch_fresh_markets(self):
        try:
            import subprocess
            result = subprocess.run(
                [sys.executable, 'c:/personal/polybot/polymarket-public-scheduled.py', '--once'],
                capture_output=True,
                text=True,
                timeout=120
            )
            if result.returncode == 0:
                logger.info("[PAPER] Fetched fresh markets")
            else:
                logger.warning(f"[PAPER] Market fetch issues: {result.stderr}")
        except Exception as e:
            logger.warning(f"[PAPER] Fetch failed: {e}")

    def _load_markets(self) -> List[Market]:
        try:
            return load_markets(MARKETS_FILE)
        except FileNotFoundError as e:
            logger.error(f"Markets file not found: {MARKETS_FILE}")
            raise

    def get_orderbook(self, token_id: str) -> Optional[Dict]:
        """Same shape as real_trading_bot.get_orderbook for alignment."""
        try:
            book = self.client.get_order_book(token_id)
            if not book.bids or not book.asks:
                return None
            best_bid = max(book.bids, key=lambda b: float(b.price))
            best_ask = min(book.asks, key=lambda a: float(a.price))
            return {
                'bid': float(best_bid.price),
                'ask': float(best_ask.price),
                'bid_size': float(best_bid.size),
                'ask_size': float(best_ask.size),
                'spread': float(best_ask.price) - float(best_bid.price)
            }
        except Exception as e:
            logger.error(f"Failed to get orderbook: {e}")
            return None

    def execute_maker_trade(self, market: Market, token_id: str, side: str) -> bool:
        """
        Simulate execute_maker_trade from real_trading_bot.
        Same pricing (AGGRESSION, MIN_ORDER_SIZE, POSITION_SIZE_USD), same flow.
        Simulates: buy always fills; sell fills with probability or becomes open position.
        """
        logger.info("=" * 80)
        logger.info(f"[PAPER] ATTEMPTING TRADE: {market.coin} {side.upper()}")
        logger.info("=" * 80)

        book = self.get_orderbook(token_id)
        if not book or book['spread'] < MIN_SPREAD:
            logger.warning("Spread too small or no orderbook data")
            return False

        logger.info(f"Orderbook - Bid: ${book['bid']:.4f}, Ask: ${book['ask']:.4f}, "
                   f"Spread: {book['spread']*100:.2f}c")

        buy_price = book['bid'] + AGGRESSION
        sell_price = book['ask'] - AGGRESSION

        if buy_price >= sell_price:
            logger.warning("Spread too tight for maker orders")
            return False

        size = max(MIN_ORDER_SIZE, POSITION_SIZE_USD / buy_price)
        size = round(size + 0.5, 2)
        if size < MIN_ORDER_SIZE:
            logger.warning(f"Order size {size:.2f} below minimum {MIN_ORDER_SIZE}")
            return False

        logger.info(f"Plan: Buy {size:.2f} shares @ ${buy_price:.4f}, Sell @ ${sell_price:.4f}")

        # Simulate: buy always fills
        filled_size = size
        self.capital -= buy_price * filled_size

        # Simulate: sell fills with probability
        sell_filled = random.random() < SIMULATE_SELL_FILL_PROBABILITY

        if sell_filled:
            self.capital += sell_price * filled_size
            gross_profit = (sell_price - buy_price) * filled_size
            net_profit = gross_profit

            trade_record = {
                'id': len(self.trades) + 1,
                'timestamp': datetime.now().strftime('%H:%M:%S'),
                'coin': market.coin,
                'side': side,
                'buy_price': buy_price,
                'sell_price': sell_price,
                'size': filled_size,
                'gross_profit': gross_profit,
                'net_profit': net_profit
            }
            self.trades.append(trade_record)

            logger.info("=" * 80)
            logger.info(f"TRADE #{trade_record['id']} COMPLETE (simulated)")
            logger.info(f"Bought {filled_size:.2f} @ ${buy_price:.4f}, Sold @ ${sell_price:.4f}")
            logger.info(f"Profit: ${net_profit:+.4f}")
            logger.info("=" * 80)
            return True

        # Sell did not fill - open position
        logger.warning("SELL order did not fill (simulated) - holding position")
        self.open_positions.append({
            'market': market.coin,
            'side': side,
            'token_id': token_id,
            'condition_id': market.condition_id,
            'shares': filled_size,
            'entry_price': buy_price,
            'entry_time': time.time(),
            'timestamp': datetime.now().strftime('%H:%M:%S')
        })
        logger.info("Position added to tracking - will monitor for profitable exit")
        return False

    def check_and_close_profitable_positions(self) -> int:
        """
        Same logic as real_trading_bot: close when profitable or max hold time.
        Simulated: no API, just update capital and move to trades.
        """
        if not self.open_positions:
            return 0

        logger.info("=" * 80)
        logger.info("[PAPER] CHECKING OPEN POSITIONS FOR PROFITABLE EXITS")
        logger.info("=" * 80)

        positions_to_keep = []
        closed_count = 0

        for pos in self.open_positions:
            try:
                book = self.get_orderbook(pos['token_id'])
                if not book:
                    positions_to_keep.append(pos)
                    continue

                current_price = book['bid']
                profit_per_share = current_price - pos['entry_price']
                total_profit = profit_per_share * pos['shares']
                hold_time = time.time() - pos.get('entry_time', time.time())

                logger.info(f"\n{pos['market']} {pos['side'].upper()}: "
                           f"Entry ${pos['entry_price']:.4f} -> Current ${current_price:.4f} "
                           f"Profit ${total_profit:+.4f} Holding {hold_time:.0f}s")

                should_close = (
                    profit_per_share >= CLOSE_PROFIT_THRESHOLD or
                    hold_time > MAX_POSITION_HOLD_TIME
                )

                if should_close:
                    reason = "Profitable" if profit_per_share >= CLOSE_PROFIT_THRESHOLD else "Max hold time"
                    logger.info(f"  -> CLOSING: {reason}")

                    self.capital += current_price * pos['shares']
                    closed_count += 1

                    self.trades.append({
                        'id': len(self.trades) + 1,
                        'timestamp': datetime.now().strftime('%H:%M:%S'),
                        'market': pos['market'],
                        'side': pos['side'],
                        'shares': pos['shares'],
                        'buy_price': pos['entry_price'],
                        'sell_price': current_price,
                        'gross_profit': total_profit,
                        'fees': 0.0,
                        'net_profit': total_profit,
                        'spread_captured': profit_per_share,
                        'type': 'position_recovery'
                    })
                else:
                    logger.info(f"  -> HOLDING: need ${CLOSE_PROFIT_THRESHOLD:.4f}/share profit")
                    positions_to_keep.append(pos)

            except Exception as e:
                logger.error(f"Error checking position {pos['market']}: {e}")
                positions_to_keep.append(pos)

        self.open_positions = positions_to_keep

        if closed_count > 0:
            logger.info(f"\n[PAPER] Closed {closed_count} position(s)")
        if self.open_positions:
            logger.info(f"Still holding {len(self.open_positions)} position(s)")
        logger.info("=" * 80)
        return closed_count

    def run(self):
        """Run paper trading - same loop structure as real_trading_bot.run()."""
        print("\n" + "=" * 80)
        print("PAPER TRADING - ALIGNED WITH REAL TRADING BOT")
        print("=" * 80)
        print(f"Starting capital: ${self.starting_balance:.2f}")
        print(f"Max trades: {MAX_TRADES}")
        print(f"Position size: ${POSITION_SIZE_USD:.2f} per trade")
        print(f"Max loss before stop: ${MAX_CAPITAL_LOSS:.2f}")
        print(f"Markets available: {len(self.markets)}")
        print(f"Position management: close when profit >= ${CLOSE_PROFIT_THRESHOLD:.4f}/share")
        print(f"Check positions every {CHECK_POSITIONS_EVERY} trades")
        print("=" * 80)
        print("\nPress Ctrl+C to stop\n")

        last_market_refresh = datetime.now()
        trades_since_position_check = 0

        try:
            while len(self.trades) < MAX_TRADES:
                if self.open_positions and trades_since_position_check >= CHECK_POSITIONS_EVERY:
                    closed = self.check_and_close_profitable_positions()
                    if closed > 0:
                        logger.info(f"[PAPER] Recovered {closed} position(s)")
                    trades_since_position_check = 0

                if (datetime.now() - last_market_refresh).seconds > 1800:
                    logger.info("[PAPER] Refreshing markets...")
                    self._fetch_fresh_markets()
                    self.markets = self._load_markets()
                    last_market_refresh = datetime.now()

                pnl = self.capital - self.starting_balance
                if pnl < -MAX_CAPITAL_LOSS:
                    logger.error(f"Max loss reached: ${pnl:.2f}")
                    break

                active_markets = [m for m in self.markets if is_market_active(m)]
                if not active_markets:
                    logger.warning("No active markets - refreshing...")
                    self._fetch_fresh_markets()
                    self.markets = self._load_markets()
                    last_market_refresh = datetime.now()
                    time.sleep(30)
                    continue

                market = random.choice(active_markets)
                side = random.choice(['up', 'down'])
                token_id = market.up_token_id if side == 'up' else market.down_token_id

                success = self.execute_maker_trade(market, token_id, side)

                if success:
                    print(f"Progress: {len(self.trades)}/{MAX_TRADES} trades completed")
                trades_since_position_check += 1

                time.sleep(5)

        except KeyboardInterrupt:
            print("\n\nStopped by user")

        self.generate_report()

    def generate_report(self):
        """Same structure as real_trading_bot.generate_report()."""
        print("\n" + "=" * 80)
        print("FINAL REPORT - PAPER TRADING")
        print("=" * 80)

        final_balance = self.capital
        pnl = final_balance - self.starting_balance
        roi = (pnl / self.starting_balance) * 100 if self.starting_balance > 0 else 0

        print(f"Starting balance: ${self.starting_balance:.2f}")
        print(f"Final balance: ${final_balance:.2f}")
        print(f"Profit/Loss: ${pnl:+.2f} ({roi:+.1f}%)")
        print()
        print(f"Total completed trades: {len(self.trades)}")

        if self.trades:
            total_profit = sum(t.get('net_profit', 0) for t in self.trades)
            avg_profit = total_profit / len(self.trades)
            print(f"Total P&L from trades: ${total_profit:+.4f}")
            print(f"Avg profit per trade: ${avg_profit:+.4f}")

        if self.open_positions:
            print("\n" + "!" * 80)
            print(f"WARNING: {len(self.open_positions)} OPEN POSITION(S) (simulated)")
            print("!" * 80)
            for i, pos in enumerate(self.open_positions, 1):
                print(f"\nPosition #{i}: {pos['market']} {pos['side'].upper()} "
                      f"{pos['shares']:.2f} shares @ ${pos['entry_price']:.4f}")
            print("!" * 80)

        if self.trades or self.open_positions:
            filename = f"paper-trading-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
            with open(filename, 'w') as f:
                json.dump({
                    'starting_balance': self.starting_balance,
                    'final_balance': final_balance,
                    'pnl': pnl,
                    'roi_percent': roi,
                    'trades': self.trades,
                    'open_positions': self.open_positions
                }, f, indent=2)
            print(f"\nResults saved to: {filename}")

        print("=" * 80)


def main():
    bot = PaperTradingBot()
    bot.run()


if __name__ == '__main__':
    main()
