#!/usr/bin/env python3
"""
REAL TRADING BOT - Polymarket Crypto Markets
WARNING: This trades with REAL MONEY!
"""

import json
import time
import logging
from datetime import datetime
from typing import Optional, Dict, List
import os

from py_clob_client.client import ClobClient
from py_clob_client.clob_types import OrderArgs, BalanceAllowanceParams, AssetType, PartialCreateOrderOptions
from py_clob_client.order_builder.constants import BUY, SELL

from trading_common import (
    MAX_TRADES,
    MAX_CAPITAL_LOSS,
    POSITION_SIZE_USD,
    MIN_SPREAD,
    MIN_ORDER_SIZE,
    POLYMARKET_BASE_URL,
    MARKETS_FILE,
    MAX_WAIT_TIME,
    CHECK_INTERVAL,
    AGGRESSION,
    CLOSE_PROFIT_THRESHOLD,
    MAX_POSITION_HOLD_TIME,
    CHECK_POSITIONS_EVERY,
    Market,
    load_markets,
    is_market_active,
)

# Setup logging
file_handler = logging.FileHandler(
    'c:/personal/polybot/real_trading.log',
    encoding='utf-8'
)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.addHandler(file_handler)
logger.addHandler(console_handler)


class RealTradingBot:
    def __init__(self, private_key: str, funder_address: str = None, auto_fetch_markets=True):
        """
        Initialize real trading bot

        Args:
            private_key: Your wallet's private key exported from Polymarket (0x...)
            funder_address: Your Polymarket proxy wallet address (the one shown on polymarket.com/settings)
                           If None, will derive from private key (use for standard EOA wallets)
            auto_fetch_markets: Fetch fresh markets before starting (default: True)
        """
        logger.info("=" * 80)
        logger.info("INITIALIZING REAL TRADING BOT")
        logger.info("=" * 80)
        logger.info("WARNING: This bot will trade with REAL MONEY!")
        logger.info(f"Safety limits: Max {MAX_TRADES} trades, Max ${MAX_CAPITAL_LOSS} loss")

        # Initialize authenticated client following official Polymarket flow
        try:
            logger.info("Step 1: Initializing client with private key...")
            # Initial client for API credential derivation
            temp_client = ClobClient(
                host=POLYMARKET_BASE_URL,
                key=private_key,
                chain_id=137  # Polygon mainnet
            )

            logger.info("Step 2: Deriving API credentials...")
            # Derive API credentials from private key
            user_api_creds = temp_client.create_or_derive_api_creds()
            logger.info("API credentials obtained successfully")

            logger.info("Step 3: Determining wallet configuration...")
            # Determine signature type and funder address
            if funder_address:
                # User provided Polymarket proxy wallet address
                signature_type = 1  # POLY_PROXY
                logger.info(f"Using POLY_PROXY wallet (signature_type=1)")
                logger.info(f"Funder (Polymarket proxy): {funder_address}")
            else:
                # Derive EOA address from private key
                from eth_account import Account
                account = Account.from_key(private_key)
                funder_address = account.address
                signature_type = 0  # EOA
                logger.info(f"Using EOA wallet (signature_type=0)")
                logger.info(f"Funder (EOA): {funder_address}")

            logger.info("Step 4: Reinitializing with full authentication...")
            # Reinitialize client with BOTH key and API credentials
            # key creates the signer, creds enable API authentication
            self.client = ClobClient(
                host=POLYMARKET_BASE_URL,
                key=private_key,
                chain_id=137,
                creds=user_api_creds,
                signature_type=signature_type,
                funder=funder_address
            )
            logger.info("Connected to Polymarket with authenticated wallet")

        except Exception as e:
            logger.error(f"Failed to initialize client: {e}")
            logger.error("Make sure your private key is valid and starts with 0x")
            raise

        # Auto-fetch fresh markets if enabled
        if auto_fetch_markets:
            self._fetch_fresh_markets()

        # Load markets (from trading_common)
        self.markets = self._load_markets()
        logger.info(f"Loaded {len(self.markets)} markets")

        # Trading state
        self.trades = []
        self.open_positions = []  # Track positions that didn't close
        self.starting_balance = None
        self.current_balance = None
        self.start_time = datetime.now()

    def _fetch_fresh_markets(self):
        """Fetch fresh markets using the scheduled fetcher"""
        logger.info("Fetching fresh markets for next 30 minutes...")
        try:
            import subprocess
            import sys

            result = subprocess.run(
                [sys.executable, 'c:/personal/polybot/polymarket-public-scheduled.py', '--once'],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode == 0:
                logger.info("Successfully fetched fresh markets")
            else:
                logger.warning(f"Market fetch had issues: {result.stderr}")

        except subprocess.TimeoutExpired:
            logger.error("Market fetch timed out after 2 minutes")
        except Exception as e:
            logger.error(f"Failed to fetch markets: {e}")
            logger.warning("Continuing with existing markets file...")

    def _load_markets(self) -> List[Market]:
        """Load markets from JSONL file (uses trading_common.load_markets)"""
        try:
            return load_markets(MARKETS_FILE)
        except FileNotFoundError as e:
            logger.error(f"Markets file not found: {MARKETS_FILE}")
            logger.error("Try manually running: python polymarket-public-scheduled.py --once")
            raise

    def is_market_active(self, market: Market) -> bool:
        """Check if market is currently active (uses trading_common.is_market_active)"""
        return is_market_active(market)

    def set_allowance(self, amount: float = 10.0):
        """
        Sync USDC allowance with Polymarket
        Note: Allowance must be approved via Polymarket.com web interface first
        """
        try:
            logger.info("Syncing USDC allowance with Polymarket...")

            # Sync allowance for COLLATERAL (USDC)
            params = BalanceAllowanceParams(
                asset_type=AssetType.COLLATERAL
            )

            result = self.client.update_balance_allowance(params)

            logger.info("Allowance synced successfully")
            return True
        except Exception as e:
            logger.warning(f"Failed to sync allowance: {e}")
            logger.warning("Make sure you've approved USDC on Polymarket.com")
            import traceback
            logger.debug(traceback.format_exc())
            return False

    def get_balance(self) -> float:
        """Get current USDC balance (COLLATERAL asset)"""
        try:
            # Request balance for COLLATERAL (USDC)
            params = BalanceAllowanceParams(
                asset_type=AssetType.COLLATERAL
            )

            balance_data = self.client.get_balance_allowance(params)

            # Handle different response formats
            if isinstance(balance_data, dict):
                # Balance is returned in smallest unit (10^6 for USDC with 6 decimals)
                balance_raw = float(balance_data.get('balance', 0))
                allowance_raw = float(balance_data.get('allowance', 0))

                # Convert from smallest unit to USDC (divide by 10^6)
                balance = balance_raw / 1_000_000
                allowance = allowance_raw / 1_000_000

                logger.info(f"Current balance: ${balance:.2f} USDC")
                logger.info(f"Current allowance: ${allowance:.2f}")
            else:
                logger.warning(f"Unexpected balance response format: {balance_data}")
                balance = 0.0

            return balance
        except Exception as e:
            logger.error(f"Failed to get balance: {e}")
            import traceback
            logger.error(traceback.format_exc())
            logger.warning("Cannot verify balance - continuing anyway")
            logger.warning("Check your balance manually at https://polymarket.com/")
            return 0.0

    def get_orderbook(self, token_id: str):
        """Fetch orderbook for token"""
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

    def get_market_info(self, condition_id: str) -> Optional[Dict]:
        """Get market information including tick_size and neg_risk"""
        try:
            market = self.client.get_market(condition_id)
            tick_size = market.get('minimum_tick_size') or market.get('tick_size') or '0.01'
            
            # Ensure tick_size is a valid string from the allowed values
            tick_size_str = str(tick_size) if tick_size else '0.01'
            
            # Valid tick sizes per Polymarket API
            valid_tick_sizes = ['0.1', '0.01', '0.001', '0.0001']
            if tick_size_str not in valid_tick_sizes:
                logger.warning(f"Invalid tick_size '{tick_size_str}', using default 0.01")
                tick_size_str = '0.01'
            
            return {
                'tick_size': tick_size_str,
                'neg_risk': market.get('neg_risk', False)
            }
        except Exception as e:
            logger.warning(f"Could not get market info: {e}")
            # Return defaults
            return {'tick_size': '0.01', 'neg_risk': False}

    def place_maker_order(self, token_id: str, condition_id: str, side: str, price: float, size: float) -> Optional[str]:
        """
        Place a limit order (maker order) following official Polymarket API

        Returns order ID or None
        """
        try:
            # Convert side to proper constant
            side_constant = BUY if side.upper() == 'BUY' else SELL

            # Get market info to create proper options
            market_info = self.get_market_info(condition_id)
            
            # Ensure tick_size is a string
            tick_size_str = str(market_info['tick_size'])
            logger.debug(f"Market info: tick_size={tick_size_str} (type: {type(tick_size_str).__name__}), neg_risk={market_info['neg_risk']}")
            
            # Create order options with market data
            options = PartialCreateOrderOptions(
                tick_size=tick_size_str,
                neg_risk=market_info['neg_risk']
            )

            # Create order args
            order_args = OrderArgs(
                token_id=token_id,
                price=price,
                size=size,
                side=side_constant
            )

            logger.info(f"Placing {side} order: {size:.2f} shares @ ${price:.4f}")

            # Submit order with proper options
            result = self.client.create_and_post_order(order_args, options)

            order_id = result.get('orderID')

            if order_id:
                logger.info(f"Order placed successfully: {order_id}")
                return order_id
            else:
                logger.error(f"Order placement failed: {result}")
                return None

        except Exception as e:
            logger.error(f"Failed to place order: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None

    def check_order_status(
        self,
        order_id: str,
        retries: int = 3,
        backoff_base: float = 1.5,
        min_interval_sec: float = 0.2,
    ) -> Dict:
        """
        Check if order has filled. Robust to transient errors so you can poll more frequently.
        Uses retries with backoff; optional min_interval_sec spaces repeated calls (e.g. 0.2 = 5/sec max).
        """
        last_call = getattr(self, "_last_order_check_time", None)
        if last_call is not None and min_interval_sec > 0:
            elapsed = time.time() - last_call
            if elapsed < min_interval_sec:
                time.sleep(min_interval_sec - elapsed)
        for attempt in range(retries):
            try:
                order = self.client.get_order(order_id)
                self._last_order_check_time = time.time()
                if not order:
                    return {"status": "UNKNOWN", "filled": False, "filled_size": 0.0, "original_size": 0.0}
                status = order.get("status") or "UNKNOWN"
                filled_size = float(
                    order.get("filled_size") or order.get("size_matched") or 0
                )
                orig = order.get("original_size")
                original_size = float(orig) if orig is not None else 0.0
                return {
                    "status": status,
                    "filled": filled_size > 0,
                    "filled_size": filled_size,
                    "original_size": original_size,
                }
            except Exception as e:
                logger.debug(f"Order check attempt {attempt + 1}/{retries}: {e}")
                if attempt < retries - 1:
                    time.sleep(backoff_base ** attempt)
                else:
                    logger.error(f"Failed to check order status after {retries} attempts: {e}")
        return {"status": "ERROR", "filled": False, "filled_size": 0.0, "original_size": 0.0}

    def cancel_order(self, order_id: str) -> bool:
        """Cancel an unfilled order"""
        try:
            self.client.cancel(order_id)
            logger.info(f"Cancelled order: {order_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to cancel order: {e}")
            return False

    def close_position_at_market(self, position: Dict) -> bool:
        """
        Close an open position by selling at market price
        Uses a market order or aggressive limit order
        """
        try:
            token_id = position['token_id']
            shares = position['shares']
            
            logger.info("=" * 80)
            logger.info(f"CLOSING POSITION: {position['market']}")
            logger.info(f"Shares to sell: {shares:.2f}")
            logger.info("=" * 80)
            
            # Get current market price
            book = self.get_orderbook(token_id)
            if not book:
                logger.error("Cannot get orderbook to close position")
                return False
            
            # Sell at current bid (taker, immediate fill)
            sell_price = book['bid']
            logger.info(f"Selling at market bid: ${sell_price:.4f}")
            
            # Place aggressive sell order AT the bid (should fill immediately)
            order_id = self.place_maker_order(token_id, position.get('condition_id', ''), 'SELL', sell_price, shares)
            if not order_id:
                logger.error("Failed to place closing order")
                return False
            
            # Wait a bit for fill
            time.sleep(5)
            status = self.check_order_status(order_id)
            
            if status['filled']:
                logger.info("✓ Position closed successfully!")
                return True
            else:
                logger.warning("Position close order did not fill immediately")
                logger.warning("Order may still be open on Polymarket")
                return False
                
        except Exception as e:
            logger.error(f"Failed to close position: {e}")
            return False

    def show_open_positions(self):
        """Display current open positions"""
        if not self.open_positions:
            logger.info("No open positions tracked by bot")
            return
        
        logger.info("=" * 80)
        logger.info(f"OPEN POSITIONS: {len(self.open_positions)}")
        logger.info("=" * 80)
        
        for i, pos in enumerate(self.open_positions, 1):
            logger.info(f"\nPosition #{i}:")
            logger.info(f"  {pos['market']} {pos['side'].upper()}")
            logger.info(f"  Shares: {pos['shares']:.2f} @ ${pos['entry_price']:.4f}")
            
            # Try to get current value
            try:
                book = self.get_orderbook(pos['token_id'])
                if book:
                    current = book['bid']
                    pnl = (current - pos['entry_price']) * pos['shares']
                    logger.info(f"  Current: ${current:.4f} (P&L: ${pnl:+.4f})")
            except:
                pass
        
        logger.info("=" * 80)

    def check_and_close_profitable_positions(self):
        """
        Check all open positions and close any that are profitable
        Returns number of positions closed
        """
        if not self.open_positions:
            return 0
        
        logger.info("=" * 80)
        logger.info("CHECKING OPEN POSITIONS FOR PROFITABLE EXITS")
        logger.info("=" * 80)
        
        positions_to_close = []
        positions_to_keep = []
        closed_count = 0
        
        for pos in self.open_positions:
            try:
                # Get current market price
                book = self.get_orderbook(pos['token_id'])
                if not book:
                    positions_to_keep.append(pos)
                    continue
                
                current_price = book['bid']
                profit_per_share = current_price - pos['entry_price']
                total_profit = profit_per_share * pos['shares']
                
                # Calculate how long we've been holding
                hold_time = time.time() - pos.get('entry_time', time.time())
                
                logger.info(f"\n{pos['market']} {pos['side'].upper()}:")
                logger.info(f"  Entry: ${pos['entry_price']:.4f} → Current: ${current_price:.4f}")
                logger.info(f"  Profit: ${total_profit:+.4f} ({profit_per_share:+.4f}/share)")
                logger.info(f"  Holding: {hold_time:.0f}s")
                
                # Decision: Close or keep?
                should_close = False
                reason = ""
                
                if profit_per_share >= CLOSE_PROFIT_THRESHOLD:
                    should_close = True
                    reason = f"Profitable (${total_profit:+.4f})"
                elif hold_time > MAX_POSITION_HOLD_TIME:
                    should_close = True
                    reason = f"Max hold time reached ({hold_time:.0f}s)"
                
                if should_close:
                    logger.info(f"  → CLOSING: {reason}")
                    
                    # Attempt to close at market price
                    success = self.close_position_at_market(pos)
                    if success:
                        closed_count += 1
                        
                        # Record as a completed trade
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
                        # Failed to close, keep trying
                        positions_to_keep.append(pos)
                else:
                    logger.info(f"  → HOLDING: Waiting for profit (need ${CLOSE_PROFIT_THRESHOLD:.4f}/share)")
                    positions_to_keep.append(pos)
                    
            except Exception as e:
                logger.error(f"Error checking position {pos['market']}: {e}")
                positions_to_keep.append(pos)
        
        # Update positions list
        self.open_positions = positions_to_keep
        
        if closed_count > 0:
            logger.info(f"\n✓ Closed {closed_count} position(s)")
        
        if self.open_positions:
            logger.info(f"Still holding {len(self.open_positions)} position(s)")
        
        logger.info("=" * 80)
        
        return closed_count

    def execute_maker_trade(self, market: Market, token_id: str, side: str) -> bool:
        """
        Execute a complete maker trade:
        1. Place buy limit order
        2. Wait for fill
        3. Place sell limit order
        4. Wait for fill

        Returns True if complete trade executed
        """
        logger.info("=" * 80)
        logger.info(f"ATTEMPTING TRADE: {market.coin} {side.upper()}")
        logger.info("=" * 80)

        # Get orderbook
        book = self.get_orderbook(token_id)
        if not book or book['spread'] < MIN_SPREAD:
            logger.warning("Spread too small or no orderbook data")
            return False

        logger.info(f"Orderbook - Bid: ${book['bid']:.4f}, Ask: ${book['ask']:.4f}, "
                   f"Spread: {book['spread']*100:.2f}c")

        # Calculate order prices (more aggressive - deeper into spread)
        buy_price = book['bid'] + AGGRESSION  # Move into spread by AGGRESSION amount
        sell_price = book['ask'] - AGGRESSION  # Move into spread by AGGRESSION amount

        if buy_price >= sell_price:
            logger.warning("Spread too tight for maker orders")
            return False

        # Calculate size ensuring it meets minimum
        size = max(MIN_ORDER_SIZE, POSITION_SIZE_USD / buy_price)
        
        # Round up to ensure we meet minimum after rounding
        size = round(size + 0.5, 2)
        
        # Final check
        if size < MIN_ORDER_SIZE:
            logger.warning(f"Order size {size:.2f} below minimum {MIN_ORDER_SIZE}")
            return False

        logger.info(f"Plan: Buy {size:.2f} shares @ ${buy_price:.4f}, "
                   f"Sell @ ${sell_price:.4f}")

        # STEP 1: Place BUY order
        buy_order_id = self.place_maker_order(token_id, market.condition_id, 'BUY', buy_price, size)
        if not buy_order_id:
            return False

        # Wait for buy order to fill
        logger.info(f"Waiting for BUY order to fill (max {MAX_WAIT_TIME}s)...")
        buy_filled = False
        start = time.time()
        check_count = 0

        while time.time() - start < MAX_WAIT_TIME:
            status = self.check_order_status(buy_order_id)
            check_count += 1
            
            if status['filled']:
                buy_filled = True
                filled_size = status['filled_size']
                elapsed = time.time() - start
                logger.info(f"BUY order filled! Got {filled_size:.2f} shares (took {elapsed:.1f}s)")
                break
            
            # Log progress every 15 seconds
            if check_count % 5 == 0:
                elapsed = time.time() - start
                logger.info(f"Still waiting... ({elapsed:.0f}s elapsed, status: {status['status']})")
            
            time.sleep(CHECK_INTERVAL)

        if not buy_filled:
            logger.warning("BUY order did not fill in time - cancelling")
            self.cancel_order(buy_order_id)
            return False

        # STEP 2: Place SELL order
        sell_order_id = self.place_maker_order(token_id, market.condition_id, 'SELL', sell_price, filled_size)
        if not sell_order_id:
            logger.error("Failed to place SELL order - HOLDING POSITION!")
            return False

        # Wait for sell order to fill
        logger.info(f"Waiting for SELL order to fill (max {MAX_WAIT_TIME}s)...")
        sell_filled = False
        start = time.time()
        check_count = 0

        while time.time() - start < MAX_WAIT_TIME:
            status = self.check_order_status(sell_order_id)
            check_count += 1
            
            if status['filled']:
                sell_filled = True
                elapsed = time.time() - start
                logger.info(f"SELL order filled! Trade complete (took {elapsed:.1f}s)")
                break
            
            # Log progress every 15 seconds
            if check_count % 5 == 0:
                elapsed = time.time() - start
                logger.info(f"Still waiting... ({elapsed:.0f}s elapsed, status: {status['status']})")
            
            time.sleep(CHECK_INTERVAL)

        if not sell_filled:
            logger.warning("SELL order did not fill in time - cancelling")
            self.cancel_order(sell_order_id)
            logger.error("=" * 80)
            logger.error("CRITICAL: HOLDING OPEN POSITION!")
            logger.error(f"Asset: {market.coin} {side.upper()}")
            logger.error(f"Shares: {filled_size:.2f}")
            logger.error(f"Entry price: ${buy_price:.4f}")
            logger.error("=" * 80)
            
            # Track open position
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

        # Calculate profit
        gross_profit = (sell_price - buy_price) * filled_size
        fees = 0.0  # Maker has no fees
        net_profit = gross_profit - fees

        # Record trade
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
        logger.info(f"TRADE #{trade_record['id']} COMPLETE")
        logger.info(f"Bought {filled_size:.2f} @ ${buy_price:.4f}")
        logger.info(f"Sold {filled_size:.2f} @ ${sell_price:.4f}")
        logger.info(f"Profit: ${net_profit:+.4f}")
        logger.info("=" * 80)

        return True

    def run(self):
        """Run the trading bot"""
        print("\n" + "=" * 80)
        print("REAL TRADING BOT - STARTING")
        print("=" * 80)
        print(f"WARNING: Trading with REAL MONEY!")
        print(f"Max trades: {MAX_TRADES}")
        print(f"Position size: ${POSITION_SIZE_USD:.2f} per trade")
        print(f"Max loss before stop: ${MAX_CAPITAL_LOSS:.2f}")
        print(f"Markets available: {len(self.markets)}")
        print(f"Auto-refresh: Markets updated at startup and every 30 min")
        print("=" * 80)

        # Set USDC allowance (required for trading)
        logger.info("Setting up USDC allowance...")
        self.set_allowance(10.0)

        # Get starting balance
        self.starting_balance = self.get_balance()

        if self.starting_balance == 0.0:
            logger.warning("Could not verify balance from API")
            logger.warning("Continuing anyway - check balance manually")
            print("\n⚠️ Could not verify balance automatically")
            print("Check your balance at: https://polymarket.com/")
            print()
            confirm = input("Continue anyway? (yes/no): ")
            if confirm.lower() != 'yes':
                logger.info("User cancelled - balance not verified")
                return
            self.starting_balance = float(input("Enter your current balance manually: $"))

        if self.starting_balance < POSITION_SIZE_USD * 2:
            logger.error(f"Insufficient balance: ${self.starting_balance:.2f}")
            logger.error(f"Need at least ${POSITION_SIZE_USD * 2:.2f} to trade")
            return

        print(f"\nStarting balance: ${self.starting_balance:.2f} USDC")
        print("\n⚠️  IMPORTANT: Make sure you've approved USDC allowance on Polymarket.com")
        print("   Visit: https://polymarket.com/ > Connect Wallet > Approve USDC")
        print("\n📊 Position Management: Bot will automatically close profitable positions")
        print(f"   - Close when profit >= ${CLOSE_PROFIT_THRESHOLD:.4f} per share")
        print(f"   - Check positions every {CHECK_POSITIONS_EVERY} trades")
        print(f"   - Max hold time: {MAX_POSITION_HOLD_TIME}s for losing positions")
        print("\nPress Ctrl+C to stop at any time\n")

        import random
        last_market_refresh = datetime.now()
        trades_since_position_check = 0

        try:
            while len(self.trades) < MAX_TRADES:
                # Check and close profitable positions periodically
                if self.open_positions and trades_since_position_check >= CHECK_POSITIONS_EVERY:
                    closed = self.check_and_close_profitable_positions()
                    if closed > 0:
                        logger.info(f"✓ Recovered {closed} position(s) - continuing trading")
                    trades_since_position_check = 0
                
                # Refresh markets every 30 minutes
                if (datetime.now() - last_market_refresh).seconds > 1800:  # 30 minutes
                    logger.info("Refreshing markets (30 min elapsed)...")
                    self._fetch_fresh_markets()
                    self.markets = self._load_markets()
                    last_market_refresh = datetime.now()
                    logger.info(f"Loaded {len(self.markets)} fresh markets")
                
                # Check balance
                self.current_balance = self.get_balance()
                pnl = self.current_balance - self.starting_balance

                if pnl < -MAX_CAPITAL_LOSS:
                    logger.error(f"Max loss reached: ${pnl:.2f}")
                    break

                # Filter to only active markets
                active_markets = [m for m in self.markets if self.is_market_active(m)]
                
                if not active_markets:
                    logger.warning(f"No active markets available (checked {len(self.markets)} markets)")
                    logger.info("Refreshing markets to find new opportunities...")
                    self._fetch_fresh_markets()
                    self.markets = self._load_markets()
                    last_market_refresh = datetime.now()
                    time.sleep(30)
                    continue
                
                logger.debug(f"Found {len(active_markets)} active markets out of {len(self.markets)} total")
                
                # Find opportunity
                market = random.choice(active_markets)
                side = random.choice(['up', 'down'])
                token_id = market.up_token_id if side == 'up' else market.down_token_id

                # Try to execute trade
                success = self.execute_maker_trade(market, token_id, side)

                if success:
                    print(f"Progress: {len(self.trades)}/{MAX_TRADES} trades completed")
                    trades_since_position_check += 1
                else:
                    # Still increment counter even if trade failed
                    # This ensures we check positions regularly
                    trades_since_position_check += 1

                # Rate limiting
                time.sleep(5)

        except KeyboardInterrupt:
            print("\n\nStopped by user")

        # Final report
        self.generate_report()

    def generate_report(self):
        """Generate final trading report"""
        print("\n" + "=" * 80)
        print("FINAL REPORT - REAL TRADING")
        print("=" * 80)

        final_balance = self.get_balance()
        pnl = final_balance - self.starting_balance
        roi = (pnl / self.starting_balance) * 100 if self.starting_balance > 0 else 0

        print(f"Starting balance: ${self.starting_balance:.2f}")
        print(f"Final balance: ${final_balance:.2f}")
        print(f"Profit/Loss: ${pnl:+.2f} ({roi:+.1f}%)")
        print()
        print(f"Total completed trades: {len(self.trades)}")

        if self.trades:
            total_profit = sum(t['net_profit'] for t in self.trades)
            avg_profit = total_profit / len(self.trades)

            print(f"Total P&L from trades: ${total_profit:+.4f}")
            print(f"Avg profit per trade: ${avg_profit:+.4f}")

        # Report open positions
        if self.open_positions:
            print("\n" + "!" * 80)
            print(f"WARNING: {len(self.open_positions)} OPEN POSITION(S)!")
            print("!" * 80)
            
            for i, pos in enumerate(self.open_positions, 1):
                print(f"\nPosition #{i}:")
                print(f"  Market: {pos['market']} {pos['side'].upper()}")
                print(f"  Shares: {pos['shares']:.2f}")
                print(f"  Entry price: ${pos['entry_price']:.4f}")
                print(f"  Time: {pos['timestamp']}")
                
                # Try to get current value
                try:
                    book = self.get_orderbook(pos['token_id'])
                    if book:
                        current_price = book['bid']
                        unrealized_pnl = (current_price - pos['entry_price']) * pos['shares']
                        print(f"  Current bid: ${current_price:.4f}")
                        print(f"  Unrealized P&L: ${unrealized_pnl:+.4f}")
                except:
                    pass
            
            print("\n" + "!" * 80)
            print("These positions are still open on your Polymarket account.")
            print("You can:")
            print("1. Close them manually at polymarket.com")
            print("2. Let the bot try to close them at market price")
            print("!" * 80)
            
            # Offer to close positions
            try:
                response = input("\nClose open positions now? (yes/no): ").strip().lower()
                if response == 'yes':
                    print("\nClosing positions...")
                    for pos in self.open_positions:
                        self.close_position_at_market(pos)
                        time.sleep(2)
            except:
                pass

        # Save to file
        if self.trades or self.open_positions:
            filename = f"real-trading-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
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
    print("\n" + "=" * 80)
    print("POLYMARKET REAL TRADING BOT")
    print("=" * 80)
    print("\nWARNING: This bot trades with REAL MONEY!")
    print("\nYou need:")
    print("1. Private key exported from Polymarket")
    print("2. USDC balance in your Polymarket account")
    print("3. Your Polymarket proxy wallet address")
    print("\n" + "=" * 80)

    # Get private key
    private_key = os.getenv('POLYMARKET_PRIVATE_KEY')

    if not private_key:
        print("\nPrivate key not found in environment variable.")
        print("\nTo set it:")
        print("  export POLYMARKET_PRIVATE_KEY='0xyour_private_key_here'")
        print("\nOR enter it now (CAREFUL - will be visible!):")
        private_key = input("Private key (0x...): ").strip()

    if not private_key:
        print("No private key provided. Exiting.")
        return

    # Get funder address (Polymarket proxy wallet)
    funder_address = os.getenv('POLYMARKET_PROXY_ADDRESS')
    
    if not funder_address:
        print("\n" + "=" * 80)
        print("POLYMARKET PROXY WALLET ADDRESS")
        print("=" * 80)
        print("\nIf your balance is in Polymarket (not your external wallet),")
        print("you need to provide your Polymarket proxy wallet address.")
        print("\nFind it at: https://polymarket.com/settings")
        print("(Look for the address shown below your name/username)")
        print("\nTo set it:")
        print("  export POLYMARKET_PROXY_ADDRESS='0xyour_proxy_address_here'")
        print("\nOR enter it now:")
        funder_input = input("Proxy wallet address (0x...) or press Enter to skip: ").strip()
        funder_address = funder_input if funder_input else None

    print("\n" + "=" * 80)
    print("FINAL CONFIRMATION")
    print("=" * 80)
    print(f"Max trades: {MAX_TRADES}")
    print(f"Position size: ${POSITION_SIZE_USD:.2f} per trade")
    print(f"Max loss: ${MAX_CAPITAL_LOSS:.2f}")
    if funder_address:
        print(f"Polymarket proxy wallet: {funder_address}")
    else:
        print("Using EOA wallet (derived from private key)")
    print()

    confirm = input("Type 'START' to begin real trading: ")

    if confirm.upper() != 'START':
        print("Cancelled.")
        return

    # Initialize and run bot
    bot = RealTradingBot(private_key, funder_address=funder_address)
    bot.run()


if __name__ == '__main__':
    main()
