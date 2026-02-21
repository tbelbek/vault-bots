# Spread Optimization Testing - Sweet Spot Analysis

**Date:** 2026-02-15  
**New Tests:** 6 spread optimization tests  
**Total Tests:** 169 (all passing ✅)

---

## 🎯 Key Finding: Optimal Spread Depends on Hedge Quality

### Conservative Hedge Scenarios (Low hedge gain)
**Optimal Strategy:** Wide spread (0.05 - 0.10)

Example (Hedge +1¢):
```
Spread: 0.05 → P&L: $0.12
Spread: 0.00 → P&L: $0.10
```

**Why?** When hedge gain is small, maximize tokens on DOWN leg (buy cheaper).

---

### Excellent Hedge Scenarios (High hedge gain)
**Optimal Strategy:** Tight spread (0.00 - 0.02)

Example (Hedge +4¢):
```
Spread: 0.00 → P&L: $0.40
Spread: 0.05 → P&L: $0.31
```

**Why?** When hedge gain is high, maximize token quantity (lower avg entry price).

---

## 📊 Full Analysis: Profitable Hedge Scenario

**Scenario:** Entry ~$0.48, Hedge $0.51 (+3¢), Exit $0.48  
**Position Size:** $10 ($5 per leg)

| Spread | UP Entry | DOWN Entry | UP Tokens | DOWN Tokens | P&L   |
|--------|----------|------------|-----------|-------------|-------|
| 0.00   | $0.480   | $0.480     | 10        | 10          | $0.30 |
| 0.02   | $0.490   | $0.470     | 10        | 10          | $0.30 |
| 0.04   | $0.500   | $0.460     | 10        | 10          | $0.30 |
| 0.06   | $0.510   | $0.450     | 9         | 11          | $0.33 |
| 0.08   | $0.520   | $0.440     | 9         | 11          | $0.35 |
| **0.10** | **$0.530** | **$0.430** | **9** | **11** | **$0.37** ✅ |

**Sweet Spot:** 0.10 spread → +23% more profit vs tight spread

---

## 📉 Loss Scenario Analysis

**Scenario:** Entry ~$0.48, Hedge $0.46 (-2¢), Exit $0.48  
**Goal:** Minimize loss

| Spread | UP Entry | DOWN Entry | P&L     | Status |
|--------|----------|------------|---------|--------|
| 0.00   | $0.480   | $0.480     | -$0.20  | LOSS   |
| 0.05   | $0.505   | $0.455     | -$0.15  | LOSS   |
| **0.10** | **$0.530** | **$0.430** | **-$0.08** | **LOSS** ✅ |

**Sweet Spot:** 0.10 spread → -60% less loss vs tight spread

---

## 🔍 Multi-Scenario Comparison

| Hedge Gain | Optimal Spread | P&L   | Tokens |
|------------|----------------|-------|--------|
| +1¢        | 0.05           | $0.12 | 9      |
| +2¢        | 0.05           | $0.21 | 9      |
| +3¢        | 0.00           | $0.30 | 10     |
| +4¢        | 0.00           | $0.40 | 10     |

**Pattern:** Higher hedge gain → prefer tight spread (more tokens)

---

## 💡 Strategy Insights

### 1. Spread vs Token Tradeoff
- **Tight spread** → More tokens (lower entry price)
- **Wide spread** → Fewer tokens, but better price asymmetry

### 2. When to Widen Spread
✅ Poor hedge expected (small price movement)  
✅ Loss scenario (minimize damage)  
✅ Want to maximize DOWN leg advantage

### 3. When to Tighten Spread
✅ Excellent hedge expected (large price movement)  
✅ Token quantity matters (liquidity concerns)  
✅ Want to maximize hedge leg gain

### 4. Cost Target Constraint
- Combined cost must be ≤ $0.99
- High spreads get auto-skipped if over limit
- Base price affects max allowable spread

---

## 🧪 Test Coverage

**Test File:** `tests/test_spread_optimization.py`

**Tests:**
1. ✅ `test_tight_vs_wide_spread_basic` - Basic spread comparison
2. ✅ `test_find_optimal_spread_profitable_scenario` - Profit maximization
3. ✅ `test_find_optimal_spread_loss_scenario` - Loss minimization
4. ✅ `test_spread_vs_tokens_tradeoff` - Token quantity analysis
5. ✅ `test_cost_target_constraint` - Cost limit enforcement
6. ✅ `test_multiple_hedge_scenarios` - Multi-scenario optimization

**Execution:** 0.01 seconds (all 6 tests)

---

## 🎓 Practical Application

### Recommended Strategy:

**1. Predict hedge movement:**
- Small expected gain (<2¢) → Use **wide spread (0.05-0.10)**
- Large expected gain (≥3¢) → Use **tight spread (0.00-0.02)**

**2. Fallback for uncertainty:**
- Use **medium spread (0.03-0.05)** as balanced default
- Acceptable for most scenarios

**3. Loss prevention:**
- If hedge might go negative → Use **widest allowable spread**
- Helps minimize downside

---

## 📝 Implementation Notes

**SpreadOptimizer Class:**
```python
optimizer = SpreadOptimizer(
    initial_balance=100.0,
    position_size=10.0
)

result = optimizer.find_optimal_spread(
    hedge_price=0.51,
    exit_price=0.48,
    base_price=0.48,
    spread_range=[0.00, 0.02, 0.04, 0.06, 0.08, 0.10]
)

print(f"Optimal spread: {result['optimal']['spread']}")
print(f"Expected P&L: ${result['optimal']['pnl']:.2f}")
```

**Output Includes:**
- All tested spreads with P&L
- Optimal spread + metrics
- Token quantities for each scenario
- Entry costs and exit values

---

## 🚀 Next Steps

**Potential Enhancements:**
1. Dynamic spread adjustment based on predicted hedge
2. Multi-leg spread optimization (3+ legs)
3. Time-decay considerations (market closing)
4. Liquidity constraints (orderbook depth)
5. Risk-adjusted optimization (Sharpe ratio)

**Current Status:**
- ✅ Spread optimization framework complete
- ✅ Profitable and loss scenarios tested
- ✅ Cost target constraint enforced
- ✅ Multi-scenario analysis working
