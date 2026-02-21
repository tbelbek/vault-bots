# Test Improvement Plan - Polybot

## Current State
- **Overall Coverage:** 19% (1452 statements, 1176 missed)
- **Test Count:** 67 tests
- **Test Types:** Mostly unit tests, minimal integration/flow tests
- **Data-Driven Tests:** None (no CSV fixtures)

## Goals
1. ✅ Increase coverage to 60-80% across all modules
2. ✅ Add flow/integration tests for business rules
3. ✅ Add CSV-based market condition tests
4. ✅ Test edge cases and error handling

---

## Phase 1: Safety Module (Priority Critical)
**Target:** 80%+ coverage | **Time:** 30 min

### New Tests
- `tests/test_safety_comprehensive.py`
  - ✅ Test max position limits
  - ✅ Test exposure calculations
  - ✅ Test position size validation
  - ✅ Test safety violations & exceptions
  - ✅ Test edge cases (zero balance, negative values)

**CSV Fixtures:**
- `tests/fixtures/safety_scenarios.csv`
  - Columns: balance, position_size, max_positions, max_exposure_pct, should_pass, expected_error

---

## Phase 2: Hedge Strategy Flow Tests
**Target:** 60%+ coverage | **Time:** 45 min

### New Tests
- `tests/test_hedge_5min_flow.py` (Integration)
  - ✅ Full entry flow (dual limit orders)
  - ✅ First fill → hedge placement flow
  - ✅ Hedge fill → position close flow
  - ✅ Emergency hedge flow (timeout)
  - ✅ Cancel unfilled leg flow
  - ✅ Parallel market management (max 3)

**CSV Fixtures:**
- `tests/fixtures/market_orderbook_snapshots.csv`
  - Columns: timestamp, slug, up_bid, up_ask, down_bid, down_ask, spread, expected_action
- `tests/fixtures/hedge_scenarios.csv`
  - Columns: entry_price, hedge_price, cost, profit_target, stop_loss, expected_exit

---

## Phase 3: Position Manager
**Target:** 60%+ coverage | **Time:** 30 min

### New Tests
- `tests/test_position_manager_comprehensive.py`
  - ✅ Position lifecycle (entry → hedge → exit)
  - ✅ Profit target exit conditions
  - ✅ Stop-loss exit conditions
  - ✅ Hedged position detection
  - ✅ Position state persistence

**CSV Fixtures:**
- `tests/fixtures/position_scenarios.csv`
  - Columns: entry_price, current_price, hedge_price, is_hedged, profit_target, stop_loss, should_exit, exit_reason

---

## Phase 4: Trading Engine
**Target:** 50%+ coverage | **Time:** 30 min

### New Tests
- `tests/test_trading_engine_comprehensive.py`
  - ✅ Order placement validation
  - ✅ Order size calculations
  - ✅ Pending exposure tracking
  - ✅ Order fill detection
  - ✅ Order cancellation

**CSV Fixtures:**
- `tests/fixtures/order_scenarios.csv`
  - Columns: token_id, price, size_usd, balance, should_succeed, expected_error

---

## Phase 5: Data Collector
**Target:** 40%+ coverage | **Time:** 20 min

### New Tests
- `tests/test_data_collector_comprehensive.py`
  - ✅ Market data fetching
  - ✅ Orderbook parsing
  - ✅ Price extraction
  - ✅ Error handling (API failures)

---

## Phase 6: End-to-End Flow Tests
**Target:** Full business logic validation | **Time:** 45 min

### New Tests
- `tests/test_e2e_hedge_flow.py`
  - ✅ **Scenario 1:** Perfect hedge (both fill, profit)
  - ✅ **Scenario 2:** Emergency hedge (timeout)
  - ✅ **Scenario 3:** Stop-loss triggered
  - ✅ **Scenario 4:** Spread too wide (skip entry)
  - ✅ **Scenario 5:** Parallel markets (3 simultaneous)

**CSV Fixtures:**
- `tests/fixtures/e2e_scenarios.csv`
  - Full market conditions, expected bot actions, expected outcomes

---

## Test Infrastructure

### Fixtures Setup
```python
# tests/conftest.py
import csv
import pytest
from pathlib import Path

@pytest.fixture
def load_csv_scenarios(request):
    """Load CSV test scenarios"""
    csv_path = Path(__file__).parent / "fixtures" / request.param
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        return list(reader)

@pytest.fixture
def mock_client():
    """Mock Polymarket client"""
    pass

@pytest.fixture
def mock_config():
    """Mock config with default hedge settings"""
    pass
```

### CSV Fixture Format Example
```csv
# tests/fixtures/hedge_scenarios.csv
scenario_name,entry_price,hedge_price,cost,profit_target,stop_loss,expected_exit,exit_reason
perfect_hedge,0.50,0.48,0.98,0.99,0.70,True,profit_target
stop_loss,0.50,0.30,0.80,0.99,0.70,True,stop_loss
no_exit,0.50,0.48,0.98,0.99,0.70,False,none
```

---

## Implementation Order

1. **Setup infrastructure** (conftest.py, fixtures folder) - 15 min
2. **Phase 1: Safety** (critical) - 30 min
3. **Phase 2: Hedge flow** (core logic) - 45 min
4. **Phase 3: Position manager** - 30 min
5. **Phase 4: Trading engine** - 30 min
6. **Phase 5: Data collector** - 20 min
7. **Phase 6: E2E flows** - 45 min

**Total Time:** ~3.5 hours
**New Tests:** ~100+ tests (total ~170)
**Expected Coverage:** 60-70%

---

## Verification

After each phase:
```bash
pytest tests/ --cov=modules --cov-report=term-missing
```

Final check:
```bash
pytest tests/ --cov=modules --cov-report=html
# Open htmlcov/index.html
```

---

## Success Metrics

✅ Coverage > 60% overall
✅ Safety module > 80%
✅ Core modules (hedge, position, trading) > 50%
✅ 100+ total tests
✅ CSV-driven test scenarios
✅ Full flow tests for main business logic
✅ All 67 existing tests still passing

