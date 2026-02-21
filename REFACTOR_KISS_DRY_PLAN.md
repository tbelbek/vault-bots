# KISS + DRY Refactoring Plan

## 🎯 Goals
1. **KISS (Keep It Simple, Stupid)**: Simplify complex code, reduce cognitive load
2. **DRY (Don't Repeat Yourself)**: Extract common patterns, remove duplication
3. **Single Responsibility**: Each class/function does ONE thing well
4. **Readability**: Code should be self-documenting

---

## 📊 Current State Analysis

### File Sizes
```
bot.py:                246 lines ✅ (acceptable)
data_collector.py:     512 lines ⚠️ (could be better)
hedge_5min.py:         544 lines ⚠️ (could be split)
position_manager.py:  1128 lines 🔴 (TOO BIG - contains copy trading code)
trading_engine.py:     590 lines ⚠️ (contains copy trading code)
safety.py:             151 lines ✅ (good)
order_check.py:        139 lines ✅ (good)
logger_config.py:       57 lines ✅ (good)
```

### Major Issues

#### 1. PositionManager (1128 lines)
**Problem:** Huge `check_exit_conditions()` function (~550 lines)
- Contains copy trading logic (wallet_orders, target_sells)
- Contains generic loss_stop logic
- Contains hedge_5min specific logic
- Too many responsibilities!

**Solution:** 
- Remove copy trading code
- Extract hedge-specific exit logic to `HedgeExitChecker` class
- Simplify to just: price updates + exit delegation

#### 2. TradingEngine (590 lines)
**Name is misleading:** Called "CopyTradingEngine" but used for hedge
**Problem:** Contains copy trading specific methods

**Solution:**
- Rename to `OrderEngine` (more accurate)
- Remove copy trading methods
- Keep only: place_limit_order, place_market_order, get_filled_orders

#### 3. HedgeFiveMinStrategy (544 lines)
**Problem:** Single class doing too much
- Market scanning
- Order placement
- Hedge evaluation
- Emergency hedge

**Solution:** Split into smaller focused classes:
- `MarketScanner`: Find 5m markets
- `EntryManager`: Place dual limit orders
- `HedgeManager`: Evaluate and place hedge orders
- `HedgeFiveMinStrategy`: Orchestrate the above

#### 4. DataCollector (512 lines)
**Problem:** Too many responsibilities
- Balance fetching
- Position fetching  
- Market data fetching
- Price caching
- Orderbook fetching

**Solution:** Split into:
- `PolymarketClient`: Thin wrapper around py_clob_client
- `PriceCache`: Handle caching logic
- Keep DataCollector light, delegate to above

---

## 🔨 Refactoring Steps

### Phase 1: Clean Up (Remove Copy Trading Code)

**Files to modify:**
1. `position_manager.py`
   - Remove `close_when_target_sells` logic
   - Remove `strict_target_follow` logic
   - Remove `wallet_orders` fetching
   - Remove `hedge_detector` integration
   - Remove loss_stop complexity (hedge doesn't need it yet)
   
2. `trading_engine.py`
   - Rename class: `CopyTradingEngine` → `OrderEngine`
   - Remove copy trading specific methods
   - Keep only order placement core

3. `data_collector.py`
   - Remove wallet order fetching (copy trading)
   - Simplify API methods

**Expected reduction:** ~400-500 lines removed

### Phase 2: Extract Classes (KISS)

**New files to create:**

1. `modules/hedge/market_scanner.py`
   ```python
   class MarketScanner:
       """Scans for upcoming 5-minute markets."""
       def scan_upcoming_markets() -> List[Market]
       def _fetch_market_by_slug() -> Optional[Market]
   ```

2. `modules/hedge/entry_manager.py`
   ```python
   class EntryManager:
       """Manages dual entry orders (UP + DOWN)."""
       def place_dual_orders(market: Market) -> HedgePair
       def check_fills() -> List[UnhedgedPosition]
       def cancel_unfilled() -> None
   ```

3. `modules/hedge/hedge_manager.py`
   ```python
   class HedgeManager:
       """Manages hedge orders (opposite side)."""
       def evaluate_opportunities() -> None
       def place_hedge(position: UnhedgedPosition) -> None
       def check_emergency() -> None
   ```

4. `modules/hedge/exit_checker.py`
   ```python
   class HedgeExitChecker:
       """Checks exit conditions for hedged positions."""
       def check_profit_target(position) -> bool  # 0.99
       def check_stop_loss(position) -> bool  # -70%
       def check_resolution(position) -> bool  # market ended
   ```

5. `modules/order_engine.py` (rename from trading_engine.py)
   ```python
   class OrderEngine:
       """Simple order placement wrapper."""
       def place_limit_order() -> str
       def place_market_order() -> str
       def cancel_order() -> None
       def get_order_status() -> Dict
   ```

**Expected structure:**
```
modules/
├── hedge/
│   ├── __init__.py
│   ├── strategy.py (main HedgeFiveMinStrategy)
│   ├── market_scanner.py
│   ├── entry_manager.py
│   ├── hedge_manager.py
│   └── exit_checker.py
├── order_engine.py (renamed)
├── position_manager.py (simplified)
├── data_collector.py (simplified)
├── safety.py
├── order_check.py
└── logger_config.py
```

### Phase 3: Extract Common Patterns (DRY)

**Identified duplications:**

1. **Config getattr pattern** (repeated everywhere)
   ```python
   # Before (repeated 50+ times):
   value = float(getattr(self.config, "SOME_PARAM", 0.5))
   
   # After (helper):
   class ConfigHelper:
       @staticmethod
       def get_float(config, key, default):
           return float(getattr(config, key, default))
   ```

2. **Logging patterns** (market_log repeated)
   ```python
   # Before:
   logger.info("HEDGE_5MIN ... | slug=%s question=%s", slug, question)
   
   # After:
   class HedgeLogger:
       @staticmethod
       def log_action(action, market, **kwargs):
           # Standardized format
   ```

3. **Order status checking** (repeated in hedge_5min, position_manager)
   ```python
   # Before: Duplicated logic
   status = result.get("status")
   filled = float(result.get("filled_size", 0))
   ...
   
   # After: Single source in order_check.py
   def is_order_filled(result: Dict) -> bool:
       # One implementation
   ```

4. **Price calculation** (spread, fees, profit)
   ```python
   class PriceCalculator:
       @staticmethod
       def calculate_hedge_price(entry: float, target: float) -> float
       @staticmethod
       def calculate_profit(entry: float, hedge: float, fees: float) -> float
       @staticmethod
       def total_cost(entry: float, hedge: float) -> float
   ```

### Phase 4: Simplify Data Structures

**Current:** Multiple dicts with overlapping keys
```python
position = {
    "position_id": "...",
    "token_id": "...",
    "side": "...",
    "price": ...,
    "source": "hedge_5min",
    "is_hedged": False,
    "market_id": "...",
    ...  # 15+ keys
}
```

**After:** Dedicated dataclasses
```python
@dataclass
class Position:
    id: str
    token_id: str
    side: str  # "UP" | "DOWN"
    entry_price: float
    size: float
    market: Market
    
@dataclass
class HedgedPosition(Position):
    hedge_price: float
    hedge_side: str
    profit: float
```

### Phase 5: Improve Naming

**Bad names to fix:**
- `CopyTradingEngine` → `OrderEngine`
- `check_exit_conditions()` → `find_positions_to_close()`
- `_market_log()` → `format_market_log()`
- `_get_hedge_ladder()` → `build_hedge_ladder()`
- `pending_pairs` → `entry_orders`
- `unhedged_positions` → `awaiting_hedge`

---

## 📈 Expected Results

**Before:**
```
Total Lines: 3,368
Complexity: High
Duplication: Many
Readability: Medium
```

**After:**
```
Total Lines: ~2,200 (35% reduction)
Complexity: Low
Duplication: Minimal
Readability: High
```

**Maintainability improvements:**
- Each file < 300 lines
- Each function < 50 lines
- Single responsibility per class
- Clear naming
- No copy trading code mixed in

---

## ⚠️ Testing Strategy

After each phase:
1. Run syntax check: `python3 -m py_compile bot.py modules/*.py`
2. Import test: `python3 -c "from modules.hedge.strategy import HedgeFiveMinStrategy"`
3. Config load test: `python3 -c "from bot import HedgeBot; bot = HedgeBot('config_hedge_5min.yaml')"`
4. Unit tests: `pytest tests/test_hedge_5min.py -v`

**No runtime testing until all phases complete!**

---

## 🎯 Implementation Order

1. ✅ Phase 1: Remove copy trading code (safe, low risk)
2. ✅ Phase 2: Extract classes (restructure)
3. ✅ Phase 3: DRY patterns (cleanup)
4. ✅ Phase 4: Data structures (polish)
5. ✅ Phase 5: Naming (final touch)

**Estimated time:** 2-3 hours of careful work
**Risk level:** Medium (structural changes)
**Testing required:** Yes (after completion)

---

Ready to start? 🦊
