# Refactoring Progress Tracker

## ✅ Pre-Refactoring Baseline (2026-02-14 17:30)

### Test Coverage
- **48 tests passing** (baseline + hedge_5min + exit conditions)
- All modules importable
- No syntax errors
- All config loads correctly

### Progress Update (2026-02-14 21:00)
- ✅ Removed `hedge_detector` parameter and usage (commit e3a2c37)
- ✅ Removed `wallet_orders_cache` logic (~96 lines) (commit 4c8cc93)
- ✅ Removed `_last_target_trade` dict (~10 lines) (commit 16f911a)
- ✅ **Implemented hedge-specific exit logic** (commit bdf7c1e, +39 lines):
  - Profit target: 0.99¢ (close both sides)
  - Stop-loss: -70% (close both sides)
  - Hedge pair tracking via hedge_pair_id
- ✅ Added 7 hedge exit tests + 3 loss_stop config tests
- ✅ All 53 tests passing (46 baseline + 7 hedge)
- ✅ Git commits clean and reversible
- ✅ **Cleaned trading_engine.py** (commit 9385871, -303 lines):
  - Removed copy_order() + helpers
  - CopyTradingEngine → OrderEngine
- ✅ **Cleaned data_collector.py** (commit 00196ca, -198 lines):
  - Removed wallet order fetching methods
  - Removed wallet_orders_source parameter
- ✅ All 67 tests passing (60 baseline + 7 new)
- 📍 **Phase 1 COMPLETE!** Ready for Phase 2 (KISS refactoring)

### Current State
```
modules/
├── hedge_5min.py              544 lines (hedge strategy)
├── position_manager.py       1022 lines (⚠️ still has loss_stop logic)
├── trading_engine.py          590 lines (⚠️ has copy trading code)  
├── data_collector.py          512 lines (mixed concerns)
├── safety.py                  151 lines ✅
├── order_check.py             139 lines ✅
└── logger_config.py            57 lines ✅

Total: ~2994 lines (-106 lines from copy trading removal)
```

### Test Files
- ✅ `test_baseline.py` - 19 tests (imports, instantiation, config)
- ✅ `test_hedge_5min.py` - 10 tests (hedge price logic)
- ✅ `test_position_manager_exits.py` - 14 tests (exit conditions, hedge detection, API sync)
- **Total: 43 tests passing**

---

## 🔨 Phase 1: Remove Copy Trading Code

**Goal:** Strip out all copy trading logic, keep only hedge functionality

### Files to Modify

#### 1. `position_manager.py` (1128 → 1022 lines, -106 lines so far)
**Remove:**
- [✅] `close_when_target_sells` logic (removed with wallet_orders)
- [✅] `strict_target_follow` logic (removed with wallet_orders)
- [✅] `wallet_orders` fetching (DONE - commit 4c8cc93, -96 lines)
- [✅] `hedge_detector` parameter (DONE - commit e3a2c37)
- [✅] `hedge_detector` usage (DONE - commit e3a2c37)
- [✅] `_last_target_trade` dict (DONE - commit 16f911a, -10 lines)
- [ ] Complex loss_stop config reads (hedge doesn't need yet)

**Keep:**
- [x] Position tracking (dict-based)
- [x] API sync (`fetch_positions_from_api`)
- [x] Price updates
- [x] Basic close operations

**Tests Added:**
- [✅] Hedge position detection tests (commit 3cf1012)
- [✅] Exit condition baseline tests (commit 3cf1012)
- [✅] API sync tests (commit 3cf1012)

#### 2. `trading_engine.py` (590 lines → ~300 lines)
**Remove:**
- [ ] Copy trading specific methods
- [ ] Wallet order tracking
- [ ] Target following logic

**Rename:**
- [ ] `CopyTradingEngine` → `OrderEngine`

**Keep:**
- [x] `place_limit_order`
- [x] `place_market_order`
- [x] `cancel_order`
- [x] `get_filled_orders`
- [x] `get_pending_exposure`

#### 3. `data_collector.py` (512 lines → ~350 lines)
**Remove:**
- [ ] Wallet order fetching (copy trading only)
- [ ] Target wallet tracking

**Keep:**
- [x] Balance fetching
- [x] Position fetching
- [x] Market data
- [x] Price caching
- [x] Orderbook fetching

### Testing Strategy

**Before each change:**
1. ✅ Run: `pytest tests/test_baseline.py tests/test_hedge_5min.py -v`
2. ✅ Verify: All 29 tests pass

**After each file modification:**
1. Run: `python3 -m py_compile <modified_file.py>`
2. Run: `pytest tests/test_baseline.py -v`
3. If fails → revert immediately

**After Phase 1 complete:**
1. Run full test suite
2. Manual smoke test: `python3 -c "from bot import HedgeBot; bot = HedgeBot('config_hedge_5min.yaml')"`
3. Git commit with clear message

---

## 📝 Notes

**Safety Rules:**
- ❌ No runtime testing during refactoring
- ✅ Syntax check after each file
- ✅ Keep git commits small and reversible
- ✅ Test imports after each change

**Copy Trading Code Markers:**
Look for these patterns to identify code to remove:
- `wallet_orders`
- `target_sells`
- `strict_target_follow`
- `close_when_target_sells`
- `hedge_detector`
- References to "copy" in variable names

---

## Next Steps

1. Start with `position_manager.py` (safest - most isolated)
2. Then `trading_engine.py` (rename + cleanup)
3. Finally `data_collector.py` (minor cleanup)
4. Run full test suite
5. Git commit: "Phase 1: Remove copy trading code"
