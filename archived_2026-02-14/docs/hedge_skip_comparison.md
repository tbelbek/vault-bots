# Hedge Skip Strategy Comparison

## Test Configuration

- Wallet: 0x88f46b9e5d86b4fb85be55ab0ec4004264b9d4db
- Starting Balance: $200
- Position Size: $10
- Fee Rate: 2%
- Dataset: 500 most recent closed positions

## Results Comparison

### WITHOUT --skip-second-hedge-leg (Baseline)

```
Total PnL:           $+1,389.51  (694.76% ROI)
Positions closed:    475 trades
Win rate:            65.3% (310W/165L)
Hedged positions:    323 (68.0% of entries)
Final balance:       $1,589.51
Avg hedge weight:    69.0% of portfolio
```

### WITH --skip-second-hedge-leg (First Leg Only)

```
Total PnL:           $+1,197.14  (598.57% ROI)
Positions closed:    325 trades
Win rate:            69.5% (226W/99L)
Hedged positions:    167 (51.4% of entries)
Final balance:       $1,397.14
Avg hedge weight:    55.6% of portfolio
Second legs skipped: 164 positions
```

## Analysis

### Difference

- **PnL Impact**: -$192.37 (13.8% less profit)
- **Trade Volume**: 150 fewer trades (-31.6%)
- **Win Rate**: +4.2% improvement (69.5% vs 65.3%)
- **Losses Avoided**: 66 fewer losses (165 -> 99)

### Why Less Total PnL Despite Higher Win Rate?

1. **Volume Effect**: 150 fewer trades means 150 fewer
   opportunities for profit
2. **Compounding**: In a highly profitable period (694% ROI),
   more trades = more compound growth
3. **Portfolio Efficiency**: Lower hedge weight (55.6% vs 69.0%)
   means less capital deployed
4. **Quality vs Quantity**: Higher win rate but lower absolute
   profit

### Key Insight

The target wallet's hedge strategy is **actually profitable** in
this dataset:

- Full hedging: 68% of positions, contributing to $1,389 total
  PnL
- First leg only: 51% of positions, contributing to $1,197 total
  PnL
- The 164 skipped hedge legs contributed +$192 net to total PnL

### When to Use --skip-second-hedge-leg

**Use when:**

- You want higher win rate (quality over quantity)
- You want lower portfolio volatility (55.6% vs 69% hedge weight)
- You have limited capital (fewer positions = less capital
  required)
- You distrust the hedge strategy (our earlier 28-pair analysis
  showed -$34 on hedges)

**Don't use when:**

- You want maximum total profit in trending markets
- You have sufficient capital to handle full volume
- The target wallet's overall strategy is highly profitable (like
  this 694% ROI case)
- You want to exactly replicate the target's performance

## Recommendation

For this specific target wallet
(0x88f46b9e5d86b4fb85be55ab0ec4004264b9d4db):

**Keep hedging ENABLED** (default behavior) because:

1. The overall strategy is extremely profitable (+694% ROI)
2. The hedge positions contribute positively to total PnL
3. The 4.2% win rate improvement doesn't justify -$192 in profit

**However**, the --skip-second-hedge-leg option is valuable for:

- Different market conditions (choppy vs trending)
- Different target wallets (some may have worse hedging)
- Capital-constrained scenarios
- Risk management (lower exposure, fewer positions)

## Usage

To test this on your own data:

```bash
# Baseline (full hedging)
python backtest_target_wallet.py YOUR_WALLET --mode pnl --limit 500

# First leg only
python backtest_target_wallet.py YOUR_WALLET --mode pnl --limit 500 --skip-second-hedge-leg
```

Compare the results and choose based on your priorities: total
profit vs win rate vs capital efficiency.
