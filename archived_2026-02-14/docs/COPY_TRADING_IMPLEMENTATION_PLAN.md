# Copy Trading Bot - Implementation Plan

**Project:** Polymarket Copy Trading Bot **Goal:** Automatically
mirror trades from top-performing wallets (90%+ win rate)
**Timeline:** 2-4 weeks (MVP → Production) **Expected ROI:**
$50-200/day with low risk

---

## **py_clob_client Integration Overview**

This implementation uses **py_clob_client** (Polymarket's
official Python SDK) for all API interactions:

| Operation             | py_clob_client Method                      | Used In                        |
| --------------------- | ------------------------------------------ | ------------------------------ |
| **Fetch orderbook**   | `client.get_order_book(token_id)`          | PositionManager, DataCollector |
| **Place order**       | `client.create_and_post_order(order_args)` | CopyTradingEngine              |
| **Get balance**       | `client.get_balance_allowance(params)`     | DataCollector, SafetyManager   |
| **Query orders**      | `client.get_orders(maker=wallet)`          | EventMonitor, DataCollector    |
| **Get market info**   | `client.get_market(token_id)`              | DataCollector                  |
| **Initialize client** | `ClobClient(host, key, chain_id, funder)`  | Bot.**init**                   |
| **Get order**         | `client.get_order(order_id)`               | order_check, status polling    |

**Order check robustness (frequent polling):** Use `modules.order_check.get_order_status_robust()` or a check with retries + backoff and optional `min_interval_sec` (e.g. 0.2) so you can poll every few hundred ms without hitting rate limits or failing on transient errors. See `modules/order_check.py`.

**Installation:**

```bash
pip install py-clob-client==0.8.0
```

**Key imports:**

```python
from py_clob_client.client import ClobClient
from py_clob_client.clob_types import OrderArgs, BalanceAllowanceParams, AssetType
from py_clob_client.order_builder.constants import BUY, SELL
```

---

## **PHASE 0: PREREQUISITES & SETUP (Days 1-2)**

### **0.1 Environment Setup**

- [ ] Create Python 3.10+ virtual environment

  ```bash
  python3 -m venv polymarket-env
  source polymarket-env/bin/activate
  ```

- [ ] Install dependencies

  ```bash
  pip install -r requirements.txt
  ```

- [ ] Required packages:
  ```
  py-clob-client==0.8.0      # Polymarket API
  web3==6.11.0               # Blockchain interaction
  requests==2.31.0           # HTTP requests
  python-dotenv==1.0.0       # Environment variables
  pandas==2.0.0              # Data analysis
  pydantic==2.0.0            # Data validation
  python-dateutil==2.8.2     # Date utilities
  ```

### **0.2 Polymarket Setup**

- [ ] Create Polymarket account
  - [ ] Fund with USDC ($100+ for testing)
  - [ ] Connect wallet (MetaMask recommended)
  - [ ] Export private key (STORE SECURELY)
  - [ ] Find proxy wallet address (Settings page)

- [ ] Set environment variables

  ```bash
  # .env file (DO NOT COMMIT)
  POLYMARKET_PRIVATE_KEY=0x...
  POLYMARKET_PROXY_ADDRESS=0x...
  POLYMARKET_RPC_URL=https://polygon-rpc.com
  ```

- [ ] Test API connection
  ```python
  from py_clob_client.client import ClobClient
  client = ClobClient(
      host='https://clob.polymarket.com',
      key=os.getenv('POLYMARKET_PRIVATE_KEY'),
      chain_id=137
  )
  print(client.get_balance_allowance(...))  # Should return balance
  ```

### **0.3 Identify Target Wallets**

- [ ] Research top performers
  - [ ] Visit Polymarket leaderboards/communities
  - [ ] Filter for: Win rate >90%, Profit >$100K, Activity last 7
        days
  - [ ] Collect wallet addresses (5-10 candidates)

- [ ] Create wallet tracking spreadsheet

  ```
  Wallet Address | Win Rate | Total Profit | Recent Activity | Market Focus
  0xSharky999    | 97%      | $574,313     | Daily trades    | BTC/ETH/SOL
  0xk9Q2mX4L     | 97%      | $596,000     | Daily trades    | 15-min markets
  0xgabagool22   | 95%      | $480,000     | Daily trades    | Crypto only
  ```

- [ ] Document why each wallet matters
  ```json
  {
    "0xSharky999": {
      "reason": "Highest documented win rate (97%), 13-month streak",
      "markets": "All 15-minute crypto markets",
      "avg_profit_per_trade": "$26.67",
      "consistency": "No losing days in last 30 days"
    }
  }
  ```

---

## **PHASE 1: CORE DATA COLLECTION (Days 3-5)**

### **1.1 Order Book Monitor**

Build the foundation: fetch and parse Polymarket order data using
py_clob_client

- [ ] Create `data_collector.py`

  ```python
  from py_clob_client.client import ClobClient
  from py_clob_client.clob_types import BalanceAllowanceParams, AssetType

  class PolymarketDataCollector:
      def __init__(self, client: ClobClient):
          self.client = client

      def get_market_orderbook(self, token_id: str):
          """
          Fetch orderbook for a token using py_clob_client

          Args:
              token_id: Token ID from Polymarket (e.g., '0x123abc...')

          Returns:
              {
                  'bid': float,           # Best bid price
                  'ask': float,           # Best ask price
                  'bid_size': float,      # Liquidity at bid
                  'ask_size': float,      # Liquidity at ask
                  'spread': float         # ask - bid
              }
          """
          try:
              # Use py_clob_client to fetch order book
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
              logger.error(f"Failed to get orderbook for {token_id}: {e}")
              return None

      def get_wallet_orders(self, wallet_address: str, limit: int = 50):
          """
          Fetch recent orders from a specific wallet
          Uses py_clob_client's order querying

          Args:
              wallet_address: Wallet address to query
              limit: Max orders to return

          Returns:
              List of order dictionaries with details
          """
          try:
              # Query for orders from this maker
              orders = self.client.get_orders(
                  maker=wallet_address,
                  limit=limit
              )

              parsed_orders = []
              for order in orders:
                  parsed_orders.append({
                      'id': order.get('id'),
                      'token_id': order.get('token_id'),
                      'maker': order.get('maker'),
                      'side': order.get('side'),
                      'price': float(order.get('price', 0)),
                      'size': float(order.get('size', 0)),
                      'status': order.get('status'),
                      'timestamp': order.get('created_at')
                  })

              return parsed_orders
          except Exception as e:
              logger.error(f"Failed to get orders for {wallet_address}: {e}")
              return []

      def get_market_info(self, token_id: str):
          """
          Get market metadata using py_clob_client

          Returns:
              {
                  'tick_size': str,
                  'neg_risk': bool,
                  'expiry': str
              }
          """
          try:
              # Fetch market details
              market = self.client.get_market(token_id)

              return {
                  'tick_size': market.get('minimum_tick_size', '0.01'),
                  'neg_risk': market.get('neg_risk', False),
                  'expiry': market.get('expiration_time')
              }
          except Exception as e:
              logger.error(f"Failed to get market info for {token_id}: {e}")
              return None

      def get_balance(self) -> float:
          """Get current USDC balance using py_clob_client"""
          try:
              params = BalanceAllowanceParams(
                  asset_type=AssetType.COLLATERAL
              )
              balance_data = self.client.get_balance_allowance(params)

              # USDC has 6 decimals
              balance_raw = float(balance_data.get('balance', 0))
              return balance_raw / 1_000_000
          except Exception as e:
              logger.error(f"Failed to get balance: {e}")
              return 0.0
  ```

- [ ] Test with real data
  ```bash
  python -c "
  from data_collector import PolymarketDataCollector
  collector = PolymarketDataCollector(client)
  orders = collector.get_wallet_orders('0xSharky999')
  print(f'Found {len(orders)} recent orders')
  "
  ```

### **1.2 Order Event Listener**

Listen for new trades from target wallets using py_clob_client
polling

- [ ] Create `event_monitor.py`

  ```python
  from py_clob_client.client import ClobClient
  import time
  from typing import List, Dict, Callable

  class OrderEventMonitor:
      def __init__(self, client: ClobClient, target_wallets: List[str],
                   on_new_order_callback: Callable):
          """
          Monitor target wallets for new orders

          Args:
              client: ClobClient instance
              target_wallets: List of wallet addresses to monitor
              on_new_order_callback: Function to call when new order detected
          """
          self.client = client
          self.target_wallets = set(target_wallets)
          self.on_new_order = on_new_order_callback

          # Track seen orders to avoid duplicates
          self.seen_orders = set()
          self.pending_orders = {}

          # Polling parameters
          self.poll_interval = 2  # seconds (check every 2 seconds)
          self.max_history = 10   # Check last 10 orders per wallet

      def start_listening(self):
          """
          Main polling loop - continuously check for new orders
          from target wallets using py_clob_client
          """
          logger.info(f"Starting order monitor for {len(self.target_wallets)} wallets")

          while True:
              try:
                  # Check each target wallet
                  for wallet in self.target_wallets:
                      self.check_wallet_orders(wallet)

                  # Sleep before next check
                  time.sleep(self.poll_interval)

              except Exception as e:
                  logger.error(f"Error in order monitoring: {e}")
                  time.sleep(5)  # Backoff on error

      def check_wallet_orders(self, wallet_address: str):
          """
          Check target wallet for new orders using py_clob_client

          Args:
              wallet_address: Wallet to check
          """
          try:
              # Fetch recent orders from this wallet using py_clob_client
              orders = self.client.get_orders(
                  maker=wallet_address,
                  limit=self.max_history
              )

              for order in orders:
                  order_id = order.get('id')

                  # Skip if already processed
                  if order_id in self.seen_orders:
                      continue

                  # Skip if order not open (already filled/cancelled)
                  if order.get('status') != 'open':
                      self.seen_orders.add(order_id)
                      continue

                  # New order detected!
                  logger.info(f"🎯 NEW ORDER from {wallet_address[:10]}...")
                  logger.info(f"   Order ID: {order_id}")
                  logger.info(f"   Token: {order.get('token_id')}")
                  logger.info(f"   Side: {order.get('side')}")
                  logger.info(f"   Price: ${float(order.get('price', 0)):.4f}")
                  logger.info(f"   Size: {float(order.get('size', 0)):.2f}")

                  # Track as pending
                  self.pending_orders[order_id] = order
                  self.seen_orders.add(order_id)

                  # Trigger callback (copy this order!)
                  self.on_new_order(order)

          except Exception as e:
              logger.warning(f"Failed to check orders for {wallet_address}: {e}")

      def get_pending_orders(self) -> List[Dict]:
          """Return all pending orders detected"""
          return list(self.pending_orders.values())

      def mark_order_processed(self, order_id: str):
          """Remove order from pending after processing"""
          if order_id in self.pending_orders:
              del self.pending_orders[order_id]
  ```

- [ ] Test event listener
  - [ ] Wait for target wallet to trade
  - [ ] Verify event is detected within 2-5 seconds
  - [ ] Log order details

### **1.3 Data Validation Layer**

Ensure data quality before acting on it

- [ ] Create `validators.py`

  ```python
  from pydantic import BaseModel, validator

  class OrderData(BaseModel):
      token_id: str
      maker: str
      side: str  # BUY or SELL
      price: float
      size: float
      timestamp: int

      @validator('price')
      def price_valid(cls, v):
          if v <= 0 or v > 1:
              raise ValueError("Price must be 0-1")
          return v

      @validator('size')
      def size_valid(cls, v):
          if v < 5:  # Polymarket min
              raise ValueError("Size too small")
          return v

  # Usage:
  try:
      order = OrderData(**order_dict)
  except ValidationError as e:
      logger.error(f"Invalid order: {e}")
  ```

- [ ] Test validation
  - [ ] Pass valid orders → accepted
  - [ ] Pass invalid orders → rejected with error

---

## **PHASE 2: TRADING LOGIC (Days 6-10)**

### **2.1 Copy Order Placement**

Implement the core copy-trading mechanism using py_clob_client

- [ ] Create `trading_engine.py`

  ```python
  from py_clob_client.client import ClobClient
  from py_clob_client.clob_types import OrderArgs, BalanceAllowanceParams, AssetType
  from py_clob_client.order_builder.constants import BUY, SELL

  class CopyTradingEngine:
      def __init__(self, client: ClobClient, config):
          self.client = client
          self.config = config
          self.open_positions = {}
          self.total_trades = 0

      def copy_order(self, target_order: dict) -> bool:
          """
          Execute identical order to target using py_clob_client

          Args:
              target_order: Order dict from target wallet
              {
                  'id': str,
                  'token_id': str,
                  'maker': str,
                  'side': 'BUY' or 'SELL',
                  'price': float,
                  'size': float,
                  'status': str
              }

          Returns:
              True if order placed successfully
          """
          try:
              # 1. Validate order data
              validated = self.validate_order(target_order)
              if not validated:
                  return False

              # 2. Check balance
              balance = self.get_balance()
              if balance < self.config.POSITION_SIZE_USD:
                  logger.warning(
                      f"Insufficient balance: ${balance:.2f} < "
                      f"${self.config.POSITION_SIZE_USD:.2f}"
                  )
                  return False

              token_id = target_order['token_id']
              price = float(target_order['price'])
              side_str = target_order['side'].upper()

              # 3. Create order args for py_clob_client
              side_constant = BUY if side_str == 'BUY' else SELL

              # Calculate size based on position size limit
              size = self.config.POSITION_SIZE_USD / price

              # Minimum size check (Polymarket minimum)
              if size < 5:
                  logger.warning(f"Order size {size:.2f} below minimum 5.0")
                  return False

              order_args = OrderArgs(
                  token_id=token_id,
                  price=price,
                  size=size,
                  side=side_constant
              )

              # 4. Place order using py_clob_client
              logger.info(f"Placing order: {side_str} {size:.2f} @ ${price:.4f}")

              result = self.client.create_and_post_order(order_args)
              order_id = result.get('orderID')

              if not order_id:
                  logger.error(f"No order ID returned: {result}")
                  return False

              # 5. Track position
              self.open_positions[order_id] = {
                  'target_wallet': target_order.get('maker'),
                  'target_order_id': target_order.get('id'),
                  'token_id': token_id,
                  'entry_price': price,
                  'entry_time': time.time(),
                  'size': size,
                  'side': side_str,
                  'my_order_id': order_id
              }

              self.total_trades += 1

              logger.info(
                  f"✓ COPIED ORDER {order_id} | "
                  f"Size: {size:.2f} @ ${price:.4f}"
              )

              # 6. Compare wallet order result vs mine (optional, for verification)
              target_oid = target_order.get('id')
              if target_oid:
                  from modules.order_check import compare_wallet_and_my_order
                  cmp = compare_wallet_and_my_order(
                      self.client, target_oid, order_id, min_interval_sec=0.2
                  )
                  logger.info(f"Order compare | {cmp['message']}")
                  if not cmp['in_sync']:
                      logger.warning(
                          f"Wallet vs mine: target_filled={cmp['target_filled_size']:.4f} "
                          f"my_filled={cmp['my_filled_size']:.4f}"
                      )

              return True

          except Exception as e:
              logger.error(f"Failed to copy order: {e}")
              import traceback
              logger.error(traceback.format_exc())
              return False

      def validate_order(self, order: dict) -> bool:
          """Validate order has required fields"""
          required = ['token_id', 'side', 'price', 'size']

          for field in required:
              if field not in order:
                  logger.warning(f"Order missing required field: {field}")
                  return False

          try:
              price = float(order['price'])
              size = float(order['size'])

              # Price between 0-1
              if not (0 < price < 1):
                  logger.warning(f"Invalid price: {price}")
                  return False

              # Size positive
              if size <= 0:
                  logger.warning(f"Invalid size: {size}")
                  return False

              # Valid side
              if order['side'].upper() not in ['BUY', 'SELL']:
                  logger.warning(f"Invalid side: {order['side']}")
                  return False

              return True

          except (ValueError, TypeError) as e:
              logger.warning(f"Order validation error: {e}")
              return False

      def get_balance(self) -> float:
          """Get current USDC balance using py_clob_client"""
          try:
              params = BalanceAllowanceParams(
                  asset_type=AssetType.COLLATERAL
              )
              balance_data = self.client.get_balance_allowance(params)

              # USDC has 6 decimals
              balance_raw = float(balance_data.get('balance', 0))
              balance_usdc = balance_raw / 1_000_000

              logger.debug(f"Current balance: ${balance_usdc:.2f}")
              return balance_usdc

          except Exception as e:
              logger.error(f"Failed to get balance: {e}")
              return 0.0
  ```

- [ ] Test order placement
  - [ ] Manual order → should appear on Polymarket
  - [ ] Position tracked correctly
  - [ ] Balance decreases

- [ ] **Wallet vs my order comparison:** After each copy, call `compare_wallet_and_my_order(client, target_order_id, my_order_id)` from `modules.order_check` and log the result. Use the returned `in_sync`, `target_filled_size`, `my_filled_size` to verify your fill matches the leader.

- [ ] **Robust order check for frequent polling:** For any status polling (e.g. "did my order fill?"), use `get_order_status_robust(client, order_id, min_interval_sec=0.2, retries=3)` so you can check every 200–500 ms without rate-limit or transient failures. Pass `last_call_time` from a shared variable if you have multiple order IDs to poll in sequence.

### **2.2 Position Management**

Track open positions and close them intelligently using
py_clob_client

- [ ] Create `position_manager.py`

  ```python
  from py_clob_client.client import ClobClient
  from py_clob_client.clob_types import OrderArgs
  from py_clob_client.order_builder.constants import SELL
  import time

  class PositionManager:
      def __init__(self, client: ClobClient):
          self.client = client
          self.positions = {}

      def add_position(self, position_data: dict):
          """Add open position to tracking"""
          pos_id = position_data.get('my_order_id')
          self.positions[pos_id] = position_data

      def update_market_prices(self):
          """
          Fetch current bid prices for all open positions using py_clob_client
          Updates each position with current market price
          """
          for pos_id, position in self.positions.items():
              try:
                  token_id = position['token_id']

                  # Use py_clob_client to get orderbook
                  book = self.client.get_order_book(token_id)

                  if book.bids and len(book.bids) > 0:
                      best_bid = max(book.bids, key=lambda b: float(b.price))
                      position['current_price'] = float(best_bid.price)
                  else:
                      logger.warning(f"No bids available for {token_id}")
                      position['current_price'] = None

              except Exception as e:
                  logger.error(f"Failed to update price for {pos_id}: {e}")
                  position['current_price'] = None

      def check_exit_conditions(self) -> list:
          """
          Check all positions for exit conditions

          Returns:
              List of position IDs to close
          """
          positions_to_close = []

          for pos_id, position in self.positions.items():
              current_price = position.get('current_price')

              if current_price is None:
                  logger.debug(f"Skipping {pos_id}: no price data")
                  continue

              entry_price = position['entry_price']
              hold_time = time.time() - position['entry_time']

              # Condition 1: Profit target reached
              profit_per_share = current_price - entry_price

              if profit_per_share >= 0.10:  # $0.10 minimum profit
                  positions_to_close.append(pos_id)
                  logger.info(
                      f"Close {pos_id}: Profit target "
                      f"(${profit_per_share:.4f}/share)"
                  )

              # Condition 2: Time timeout (2 minutes - odds should update)
              elif hold_time > 120:
                  positions_to_close.append(pos_id)
                  logger.info(f"Close {pos_id}: Hold time exceeded ({hold_time:.0f}s)")

              # Condition 3: Loss cutoff (>5% loss)
              elif current_price < entry_price * 0.95:
                  positions_to_close.append(pos_id)
                  logger.info(
                      f"Close {pos_id}: Loss cutoff "
                      f"(${entry_price:.4f} → ${current_price:.4f})"
                  )

          return positions_to_close

      def close_position(self, pos_id: str) -> dict:
          """
          Close a position at market (bid) price using py_clob_client

          Args:
              pos_id: Position ID to close

          Returns:
              {
                  'buy_price': float,
                  'sell_price': float,
                  'gross_profit': float,
                  'fees': float,
                  'net_pnl': float
              }
          """
          if pos_id not in self.positions:
              logger.error(f"Position {pos_id} not found")
              return None

          try:
              position = self.positions[pos_id]
              token_id = position['token_id']
              current_price = position.get('current_price')
              entry_price = position['entry_price']
              size = position['size']

              if current_price is None:
                  logger.error(f"Cannot close {pos_id}: no price data")
                  return None

              logger.info(f"Closing position {pos_id}...")

              # Execute sell at market (bid) price using py_clob_client
              sell_args = OrderArgs(
                  token_id=token_id,
                  price=current_price,
                  size=size,
                  side=SELL
              )

              sell_result = self.client.create_and_post_order(sell_args)
              sell_order_id = sell_result.get('orderID')

              if not sell_order_id:
                  logger.error(f"Failed to place sell order: {sell_result}")
                  return None

              # Calculate P&L
              buy_cost = entry_price * size
              sell_revenue = current_price * size

              # 2% taker fee on both buy and sell
              total_fees = (buy_cost + sell_revenue) * 0.02
              net_pnl = sell_revenue - buy_cost - total_fees

              result = {
                  'position_id': pos_id,
                  'token_id': token_id,
                  'buy_price': entry_price,
                  'sell_price': current_price,
                  'size': size,
                  'gross_profit': sell_revenue - buy_cost,
                  'fees': total_fees,
                  'net_pnl': net_pnl,
                  'roi_percent': (net_pnl / buy_cost) * 100 if buy_cost > 0 else 0
              }

              # Remove from tracking
              del self.positions[pos_id]

              logger.info(
                  f"✓ CLOSED {pos_id} | "
                  f"Buy: ${entry_price:.4f} → Sell: ${current_price:.4f} | "
                  f"P&L: ${net_pnl:+.4f} ({result['roi_percent']:+.1f}%)"
              )

              return result

          except Exception as e:
              logger.error(f"Failed to close position {pos_id}: {e}")
              import traceback
              logger.error(traceback.format_exc())
              return None
  ```

- [ ] Test position management
  - [ ] Add position → tracked correctly
  - [ ] Update prices → reflect current market
  - [ ] Close position → sell order placed, P&L calculated

### **2.3 Safety Checks**

Critical safeguards before any trade

- [ ] Create `safety.py`

  ```python
  class SafetyManager:
      def __init__(self, config):
          self.config = config
          self.daily_pnl = 0
          self.trades_today = 0

      def can_trade(self, position_size_usd: float) -> Tuple[bool, str]:
          """Check if trade is safe to execute"""

          # 1. Balance check
          balance = self.get_balance()
          if balance < position_size_usd:
              return False, "Insufficient balance"

          # 2. Daily loss limit
          if self.daily_pnl < -self.config.MAX_LOSS_PER_DAY:
              return False, "Daily loss limit exceeded"

          # 3. Rate limit
          if self.trades_today >= self.config.MAX_TRADES_PER_DAY:
              return False, "Daily trade limit reached"

          # 4. API health check
          if not self.is_api_healthy():
              return False, "API not responding"

          # 5. Market validation
          # (fetch orderbook, verify liquidity)

          return True, "OK"

      def is_api_healthy(self) -> bool:
          """Verify Polymarket API is responding"""
          try:
              self.client.get_balance_allowance(...)
              return True
          except:
              return False

      def record_trade(self, trade_result: Dict):
          """Log trade for daily monitoring"""
          self.daily_pnl += trade_result['net_pnl']
          self.trades_today += 1
  ```

- [ ] Test safety checks
  - [ ] With sufficient balance → allow trade
  - [ ] With low balance → block trade
  - [ ] After hitting daily loss → block all trades

---

## **PHASE 3: INTEGRATION & ORCHESTRATION (Days 11-14)**

### **3.1 Main Bot Class**

Tie everything together using py_clob_client

- [ ] Create `bot.py`

  ```python
  import os
  from py_clob_client.client import ClobClient
  from modules.data_collector import PolymarketDataCollector
  from modules.event_monitor import OrderEventMonitor
  from modules.trading_engine import CopyTradingEngine
  from modules.position_manager import PositionManager
  from modules.safety import SafetyManager
  from modules.logger_config import setup_logger

  class CopyTradingBot:
      def __init__(self, config_file: str):
          """
          Initialize bot with py_clob_client and all modules

          Args:
              config_file: Path to config.yaml
          """
          # Load configuration
          self.config = self.load_config(config_file)

          # Setup logging
          self.logger = setup_logger()
          self.logger.info("Initializing Copy Trading Bot")

          # Initialize py_clob_client with Polymarket
          private_key = os.getenv('POLYMARKET_PRIVATE_KEY')
          proxy_address = os.getenv('POLYMARKET_PROXY_ADDRESS')

          if not private_key:
              raise ValueError("POLYMARKET_PRIVATE_KEY environment variable required")

          self.client = ClobClient(
              host='https://clob.polymarket.com',
              key=private_key,
              chain_id=137,  # Polygon mainnet
              funder=proxy_address  # Optional: Polymarket proxy address
          )

          self.logger.info("Connected to Polymarket with py_clob_client")

          # Initialize modules
          self.data_collector = PolymarketDataCollector(self.client)
          self.trading_engine = CopyTradingEngine(self.client, self.config)
          self.position_manager = PositionManager(self.client)
          self.safety_manager = SafetyManager(self.client, self.config)

          # Setup event monitor with callback
          self.event_monitor = OrderEventMonitor(
              client=self.client,
              target_wallets=self.config.TARGET_WALLETS,
              on_new_order_callback=self.on_target_order_detected
          )

          self.logger.info("All modules initialized successfully")

      def load_config(self, config_file: str):
          """Load configuration from YAML file"""
          import yaml
          with open(config_file, 'r') as f:
              return type('Config', (), yaml.safe_load(f))()

      def on_target_order_detected(self, order: dict):
          """
          Callback when event monitor detects new order from target wallet

          Args:
              order: Order dict from event_monitor
          """
          self.logger.info(f"Target wallet order detected: {order['id']}")

          # Copy this order
          success = self.trading_engine.copy_order(order)

          if success:
              # Track position in position manager
              position = self.trading_engine.open_positions[list(self.trading_engine.open_positions.keys())[-1]]
              self.position_manager.add_position(position)

      def run(self):
          """Main bot loop - continuously monitor and manage positions"""
          self.logger.info("Starting Copy Trading Bot")
          self.logger.info(f"Monitoring {len(self.config.TARGET_WALLETS)} target wallets")
          self.logger.info(f"Position size: ${self.config.POSITION_SIZE_USD:.2f}")
          self.logger.info(f"Max daily loss: ${self.config.MAX_LOSS_PER_DAY:.2f}")

          from threading import Thread
          import time

          # Start event listener in background thread
          listener_thread = Thread(
              target=self.event_monitor.start_listening,
              daemon=True
          )
          listener_thread.start()
          self.logger.info("Order event monitor started")

          # Main loop
          iteration = 0
          while True:
              try:
                  iteration += 1

                  # 1. Check for new orders from target wallets (detected by event monitor)
                  pending = self.event_monitor.get_pending_orders()

                  if pending:
                      self.logger.info(f"Processing {len(pending)} pending orders")

                  for order in pending:
                      # 2. Validate order structure
                      if not self.validate_order(order):
                          self.logger.warning(f"Invalid order: {order}")
                          self.event_monitor.mark_order_processed(order.get('id'))
                          continue

                      # 3. Check if safe to trade (balance, limits, API health)
                      safe, reason = self.safety_manager.can_trade(
                          self.config.POSITION_SIZE_USD
                      )

                      if not safe:
                          self.logger.warning(f"Trade blocked: {reason}")
                          continue

                      # 4. Copy the trade using py_clob_client
                      success = self.trading_engine.copy_order(order)

                      if success:
                          # Get the just-created position
                          latest_pos_id = list(self.trading_engine.open_positions.keys())[-1]
                          position = self.trading_engine.open_positions[latest_pos_id]

                          # Add to position manager for monitoring
                          self.position_manager.add_position(position)

                          # Mark as processed
                          self.event_monitor.mark_order_processed(order['id'])

                  # 5. Update all position prices using py_clob_client orderbooks
                  if self.position_manager.positions:
                      self.position_manager.update_market_prices()

                  # 6. Check exit conditions for all open positions
                  positions_to_close = self.position_manager.check_exit_conditions()

                  for pos_id in positions_to_close:
                      result = self.position_manager.close_position(pos_id)

                      if result:
                          # Record in safety manager
                          self.safety_manager.record_trade(result)

                  # 7. Log metrics every 50 iterations (every 25 seconds)
                  if iteration % 50 == 0:
                      self.log_metrics()

              except Exception as e:
                  self.logger.error(f"Error in main loop: {e}")
                  import traceback
                  self.logger.error(traceback.format_exc())

              # Check every 500ms
              time.sleep(0.5)

      def validate_order(self, order: dict) -> bool:
          """
          Validate order before copying using py_clob_client validation

          Args:
              order: Order dict from event monitor

          Returns:
              True if valid, False otherwise
          """
          try:
              # Check required fields
              required_fields = ['id', 'token_id', 'maker', 'side', 'price', 'size', 'status']

              for field in required_fields:
                  if field not in order:
                      self.logger.warning(f"Order missing field: {field}")
                      return False

              # Validate data types
              try:
                  price = float(order['price'])
                  size = float(order['size'])
              except (ValueError, TypeError):
                  self.logger.warning(f"Invalid price/size types: {order}")
                  return False

              # Validate ranges
              if not (0 < price < 1):
                  self.logger.warning(f"Price out of range: {price}")
                  return False

              if size < 5:  # Polymarket minimum
                  self.logger.warning(f"Size below minimum: {size}")
                  return False

              if order['side'].upper() not in ['BUY', 'SELL']:
                  self.logger.warning(f"Invalid side: {order['side']}")
                  return False

              if order['status'] != 'open':
                  self.logger.debug(f"Order not open, status: {order['status']}")
                  return False

              return True

          except Exception as e:
              self.logger.error(f"Validation error: {e}")
              return False

      def log_metrics(self):
          """Log performance metrics"""
          open_count = len(self.position_manager.positions)
          daily_pnl = self.safety_manager.daily_pnl
          balance = self.data_collector.get_balance()

          self.logger.info(
              f"📊 METRICS | "
              f"Trades: {self.trading_engine.total_trades} | "
              f"Open: {open_count} | "
              f"P&L: ${daily_pnl:+.2f} | "
              f"Balance: ${balance:.2f}"
          )

          # Log individual positions
          if open_count > 0:
              self.logger.info("Open positions:")
              for pos_id, pos in self.position_manager.positions.items():
                  current = pos.get('current_price', 'N/A')
                  entry = pos.get('entry_price', 'N/A')
                  hold_time = int(time.time() - pos.get('entry_time', 0))

                  self.logger.info(
                      f"  {pos_id[:8]}... | "
                      f"{pos.get('token_id')} | "
                      f"Entry: ${entry:.4f} → Current: ${current:.4f} | "
                      f"Hold: {hold_time}s"
                  )
  ```

- [ ] Create config file (`config.yaml`)

  ```yaml
  # Polymarket settings
  POLYMARKET_BASE_URL: https://clob.polymarket.com
  RPC_URL: https://polygon-rpc.com

  # Target wallets to copy
  TARGET_WALLETS:
    - "0xSharky999..."
    - "0xk9Q2mX4L..."
    - "0xgabagool22..."

  # Trading parameters
  POSITION_SIZE_USD: 50.0
  MIN_PROFIT_PER_SHARE: 0.10
  MAX_POSITION_HOLD_TIME: 120 # seconds
  LOSS_CUTOFF: 0.95 # Exit if >5% loss

  # Safety limits
  MAX_LOSS_PER_DAY: 100.0
  MAX_TRADES_PER_DAY: 200
  MAX_CONCURRENT_POSITIONS: 5

  # Monitoring
  LOG_LEVEL: INFO
  LOG_FILE: ./logs/bot.log
  ```

- [ ] Test bot startup
  - [ ] Load config correctly
  - [ ] Connect to Polymarket API
  - [ ] Event listener starts
  - [ ] No errors in startup

### **3.2 Logging & Monitoring**

Track all actions and performance

- [ ] Create `logger_config.py`

  ```python
  import logging
  from logging.handlers import RotatingFileHandler

  def setup_logger():
      logger = logging.getLogger('copy_trading_bot')
      logger.setLevel(logging.INFO)

      # File handler (rotates every 10MB)
      fh = RotatingFileHandler(
          'logs/bot.log',
          maxBytes=10*1024*1024,
          backupCount=5
      )
      fh.setFormatter(logging.Formatter(
          '%(asctime)s - %(levelname)s - %(message)s'
      ))

      # Console handler
      ch = logging.StreamHandler()
      ch.setFormatter(logging.Formatter(
          '%(asctime)s - %(levelname)s - %(message)s'
      ))

      logger.addHandler(fh)
      logger.addHandler(ch)

      return logger
  ```

- [ ] Create trade logging

  ```python
  # Every trade should log:
  # - Timestamp
  # - Target wallet
  # - Token/Market
  # - Entry price & size
  # - Exit price
  # - P&L
  # - Reason for exit

  LOG_TEMPLATE = """
  ╔════════════════════════════════════╗
  ║ TRADE #{trade_id}
  ║ Target: {target_wallet}
  ║ Market: {token_id}
  ║ Entry:  ${entry_price:.4f} × {size:.2f} shares
  ║ Exit:   ${exit_price:.4f}
  ║ P&L:    ${pnl:+.4f} ({roi:+.1f}%)
  ║ Reason: {exit_reason}
  ╚════════════════════════════════════╝
  """
  ```

---

## **PHASE 4: TESTING (Days 15-18)**

### **4.1 Unit Tests**

Test individual components

- [ ] Create `tests/test_validators.py`

  ```python
  import pytest
  from validators import OrderData

  def test_valid_order():
      order = OrderData(
          token_id="ABC123",
          maker="0x...",
          side="BUY",
          price=0.65,
          size=10
      )
      assert order.price == 0.65

  def test_invalid_price():
      with pytest.raises(ValidationError):
          OrderData(
              token_id="ABC123",
              maker="0x...",
              side="BUY",
              price=1.5,  # Invalid: >1
              size=10
          )
  ```

- [ ] Create `tests/test_position_manager.py`

  ```python
  def test_add_position():
      manager = PositionManager(mock_client)
      manager.add_position({
          'id': 'pos1',
          'token_id': 'BTC_UP',
          'entry_price': 0.70,
          'size': 10
      })
      assert 'pos1' in manager.positions

  def test_check_exit_conditions():
      # Position with 20% profit should exit
      manager = PositionManager(mock_client)
      manager.add_position({...})
      manager.positions['pos1']['current_price'] = 0.84

      positions_to_close = manager.check_exit_conditions()
      assert 'pos1' in positions_to_close
  ```

- [ ] Run all unit tests
  ```bash
  pytest tests/ -v
  ```

### **4.2 Integration Tests**

Test full workflows

- [ ] Create `tests/test_integration.py`

  ```python
  @pytest.fixture
  def bot():
      return CopyTradingBot('test_config.yaml')

  def test_copy_order_workflow(bot):
      # 1. Simulate target wallet order
      target_order = {
          'token_id': 'BTC_UP_15MIN',
          'maker': TARGET_WALLETS[0],
          'side': 'BUY',
          'price': 0.72,
          'size': 10
      }

      # 2. Process order
      success = bot.trading_engine.copy_order(target_order)
      assert success

      # 3. Verify position created
      assert len(bot.position_manager.positions) == 1

      # 4. Verify balance decreased
      assert bot.safety_manager.get_balance() < initial_balance
  ```

- [ ] Test with sandbox/testnet first
  - [ ] No real money involved
  - [ ] Test all features
  - [ ] Verify logic works

### **4.3 Paper Trading**

Test with real orders but small sizes

- [ ] Run bot with POSITION_SIZE_USD = 0.1 (10 cents)
- [ ] Monitor for 24 hours
- [ ] Verify:
  - [ ] Orders execute correctly
  - [ ] Positions tracked properly
  - [ ] P&L calculations accurate
  - [ ] No errors/crashes
  - [ ] Logs complete and useful

---

## **PHASE 5: PRODUCTION DEPLOYMENT (Days 19-21)**

### **5.1 Pre-Production Checklist**

- [ ] Code review
  - [ ] All functions documented
  - [ ] No hardcoded values
  - [ ] Error handling comprehensive
  - [ ] Security audit (no key leaks)

- [ ] Performance testing
  - [ ] Can bot detect orders within 2-5 seconds?
  - [ ] Can bot place orders within 1 second?
  - [ ] Memory usage stable (no leaks)?
  - [ ] CPU usage reasonable (<5%)?

- [ ] Crash recovery
  - [ ] Bot crashes → auto-restart?
  - [ ] Partial order → properly handled?
  - [ ] API timeout → fallback?

- [ ] Security hardening
  - [ ] Private key in environment variable only
  - [ ] No keys in logs
  - [ ] Rate limit protection
  - [ ] Input validation on everything

### **5.2 Production Configuration**

- [ ] Create production config

  ```yaml
  # PRODUCTION settings (different from test)
  POSITION_SIZE_USD: 50.0 # Real money
  MAX_LOSS_PER_DAY: 100.0
  MAX_CONCURRENT_POSITIONS: 3 # Conservative

  # More aggressive monitoring
  LOG_LEVEL: DEBUG
  ALERT_ON_ERROR: true
  SLACK_WEBHOOK: https://hooks.slack.com/...
  ```

- [ ] Set up monitoring/alerting
  - [ ] Slack alerts on trade execution
  - [ ] Email alert if daily loss exceeded
  - [ ] Dashboard for live stats

### **5.3 Live Deployment**

- [ ] Start with reduced capital
  - [ ] Week 1: $100 total risk
  - [ ] Week 2-3: $500 total risk
  - [ ] Week 4+: Full capital if profitable

- [ ] Monitor closely first week
  - [ ] Check logs every 2 hours
  - [ ] Verify trades executing correctly
  - [ ] Monitor for unexpected behavior

- [ ] Gradual scaling
  - [ ] Increase POSITION_SIZE_USD by 2x weekly
  - [ ] Add more target wallets
  - [ ] Increase MAX_CONCURRENT_POSITIONS

---

## **PHASE 6: OPTIMIZATION & SCALING (Ongoing)**

### **6.1 Performance Monitoring**

- [ ] Track metrics weekly

  ```python
  metrics = {
      'trades_executed': 0,
      'avg_execution_time': 0,
      'win_rate': 0,
      'avg_pnl_per_trade': 0,
      'daily_profit': 0,
      'sharpe_ratio': 0,
      'drawdown': 0,
  }
  ```

- [ ] A/B test parameters
  - [ ] Different exit conditions?
  - [ ] Different position sizes?
  - [ ] Different target wallets?

### **6.2 Wallet Selection Optimization**

- [ ] Periodic re-ranking
  - [ ] Top wallets change over time
  - [ ] Drop losing wallets
  - [ ] Add new performers
  - [ ] Review monthly

- [ ] Add new markets
  - [ ] Beyond BTC/ETH/SOL
  - [ ] Politics/sports markets (higher variance but edge
        possible)

### **6.3 Advanced Features**

Once stable, add:

- [ ] Portfolio balancing
  - [ ] Limit exposure to single market
  - [ ] Diversify across targets

- [ ] Risk management
  - [ ] Volatility-based position sizing
  - [ ] Correlation analysis

- [ ] Multi-asset support
  - [ ] Copy trades across multiple blockchains
  - [ ] Different prediction markets

---

## **FILE STRUCTURE**

```
polymarket-copy-trading/
├── bot.py                          # Main bot class
├── config.yaml                     # Configuration
├── requirements.txt                # Dependencies
├── .env.example                    # Environment variables template
├── .gitignore                      # (include .env, *.log, __pycache__)
│
├── modules/
│   ├── __init__.py
│   ├── data_collector.py           # Fetch order/market data
│   ├── event_monitor.py            # Listen for blockchain events
│   ├── trading_engine.py           # Copy trade execution
│   ├── position_manager.py         # Position tracking & closing
│   ├── safety.py                   # Safety checks & limits
│   ├── validators.py               # Data validation
│   └── logger_config.py            # Logging setup
│
├── tests/
│   ├── __init__.py
│   ├── test_validators.py
│   ├── test_position_manager.py
│   ├── test_trading_engine.py
│   ├── test_integration.py
│   └── conftest.py                 # pytest fixtures
│
├── logs/
│   └── bot.log                     # (auto-generated)
│
└── docs/
    ├── SETUP.md                    # Installation guide
    ├── USAGE.md                    # How to run
    ├── TROUBLESHOOTING.md          # Common issues
    └── API_REFERENCE.md            # Function docs
```

---

## **TIMELINE SUMMARY**

| Phase                  | Days    | Tasks                                         | Deliverable             |
| ---------------------- | ------- | --------------------------------------------- | ----------------------- |
| **0: Setup**           | 1-2     | Env setup, Polymarket account, target wallets | Working dev environment |
| **1: Data Collection** | 3-5     | Order fetching, event listening, validation   | Data collection working |
| **2: Trading Logic**   | 6-10    | Copy mechanism, position mgmt, safety         | Full trading pipeline   |
| **3: Integration**     | 11-14   | Main bot, logging, monitoring                 | Runnable bot            |
| **4: Testing**         | 15-18   | Unit/integration/paper trading                | Tested & verified       |
| **5: Production**      | 19-21   | Deployment, live monitoring, alerts           | Live with real $        |
| **6: Optimization**    | Ongoing | Performance monitoring, scaling               | Profitable operation    |

**Total: 3-4 weeks to MVP**

---

## **SUCCESS CRITERIA**

Bot is production-ready when:

- [ ] All unit tests pass (100%)
- [ ] Integration tests pass in paper trading
- [ ] Detects target orders within 5 seconds consistently
- [ ] Executes copy trades within 1 second
- [ ] No crashes for 24+ hours
- [ ] Accurate P&L calculations
- [ ] Comprehensive logging
- [ ] Safety checks working (blocks bad trades)
- [ ] Documentation complete
- [ ] First week of live trading profitable (+5% ROI minimum)

---

## **RISKS & MITIGATIONS**

| Risk                   | Impact         | Mitigation                                |
| ---------------------- | -------------- | ----------------------------------------- |
| API rate limit         | Trades blocked | Implement backoff, use WebSocket          |
| Order not filling      | Stuck position | Timeout check, market order fallback      |
| Target wallet rug pull | Big loss       | Monitor wallet history, diversify targets |
| Polymarket down        | Can't trade    | Fallback exchange, pause bot              |
| Wrong entry/exit       | Loss           | Comprehensive validation, paper test      |
| Key leak               | Complete loss  | Use hardware wallet, rotate keys          |

---

## **CONTACT & SUPPORT**

- **Questions:** See `docs/TROUBLESHOOTING.md`
- **Issues:** Create GitHub issue with logs
- **Updates:** Monitor Polymarket API changelog

---

**Document Version:** 1.0 **Last Updated:** 2026-02-07
**Status:** Ready for implementation
