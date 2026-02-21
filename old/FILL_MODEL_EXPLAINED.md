# Realistic Fill Probability Model

## Overview

The paper trading script now uses a **sophisticated fill probability model** based on actual orderbook data instead of a fixed 70% probability.

## How It Works

### Fill Probability Calculation

Each maker trade is evaluated based on **4 key factors**:

### 1. Price Competitiveness (40% weight)
How much better is your limit order price?

```
Your buy: $0.5101
Market bid: $0.5100
Improvement: $0.0001 → 80% score

Your buy: $0.5110
Market bid: $0.5100
Improvement: $0.0010 → 95% score (very competitive!)
```

**Impact:**
- More competitive price = Higher fill probability
- You jump ahead in the order queue

### 2. Order Book Depth (30% weight)
How much liquidity is in the market?

```
Bid size: 500, Ask size: 400
Total: 900 shares → 90% score (deep market, lots of trading)

Bid size: 30, Ask size: 20
Total: 50 shares → 55% score (thin market, less activity)
```

**Impact:**
- More liquidity = More trading = Higher fill chance
- Also affects estimated fill time (5-60 seconds)

### 3. Spread Size (20% weight)
How wide is the bid-ask spread?

```
Spread: 5% of mid price → 95% score (wide spread, active trading)
Spread: 0.5% of mid price → 50% score (tight spread, competitive)
```

**Impact:**
- Wider spreads = More room for your order = More activity
- Tight spreads = Competitive market = Lower fill rate

### 4. Price Level (10% weight)
Where is the market trading?

```
Mid price: $0.50 (50/50 odds) → 85% score (most active)
Mid price: $0.90 (90% likely) → 40% score (less active)
```

**Impact:**
- Mid-range prices (40-60¢) have most activity
- Extreme prices have less trading volume

## Example Calculations

### Scenario 1: Deep, Active Market
```
Market: BTC UP/DOWN
Bid: $0.51, Ask: $0.53 (2¢ spread)
Depth: 800 shares
Your buy: $0.5101

Price competitiveness: 80% (good improvement)
Order book depth: 90% (deep market)
Spread size: 85% (wide 2¢ spread)
Price level: 85% (mid-range)

Final fill probability: 86%
Estimated fill time: 5 seconds
```

### Scenario 2: Thin, Tight Market
```
Market: ETH UP/DOWN
Bid: $0.48, Ask: $0.485 (0.5¢ spread)
Depth: 40 shares
Your buy: $0.4801

Price competitiveness: 65% (small improvement)
Order book depth: 30% (very thin)
Spread size: 50% (tight spread)
Price level: 70% (decent range)

Final fill probability: 47%
Estimated fill time: 60 seconds
```

## What You'll See

### During Trading

```
  1. Bitcoin  UP   [MAKER] | Buy:$0.5101 Sell:$0.5299 Spread: 1.98¢ |
     Fill:86% ~5s Profit:$+0.1560 | Capital:$50.16
```

Shows:
- **Fill:86%** - This order had 86% chance to fill
- **~5s** - Estimated 5 seconds to fill
- Actually filled (you're seeing a successful trade)

### When Orders Don't Fill

```
[NO_FILL] Bitcoin UP | FillProb:42% Depth:35 Spread:0.8%
```

Shows why it didn't fill:
- Low fill probability (42%)
- Thin market (only 35 shares depth)
- Tight spread (0.8%)

### Final Report

```
Maker Fill Statistics:
  Avg Fill Probability: 73.5%
  Avg Fill Time: 12 seconds
  Avg Market Depth: 342 shares
  Note: These filled trades had 74% chance to fill
```

This tells you:
- Average fill rate for successful trades
- How long fills typically take
- Typical market depth you're trading in

## CSV Export Includes

New columns in the CSV:
- `Fill_Probability` - Calculated probability (0.0-1.0)
- `Fill_Time_Sec` - Estimated time to fill
- `Market_Depth` - Total bid + ask liquidity

Analyze in Excel:
- Which markets have best fill rates?
- Correlation between depth and profitability?
- Optimal spread sizes?

## Realism vs Simple Model

### Old Model (Fixed 70%):
```
Every trade: 70% chance to fill
No consideration of market conditions
```

### New Model (Dynamic):
```
Deep market, competitive price: 90% chance
Thin market, tight spread: 40% chance
Accounts for actual orderbook data
```

## Impact on Results

### More Realistic Because:
- ✅ Considers actual market liquidity
- ✅ Rewards competitive pricing
- ✅ Accounts for market conditions
- ✅ Estimates time to fill
- ✅ Probability varies by market (30-95%)

### Still Simplified:
- ⚠️ Doesn't model price movement over time
- ⚠️ Assumes instant decision (no delays)
- ⚠️ No partial fills
- ⚠️ No market impact from your order
- ⚠️ Probabilities are estimates

## Bottom Line

**The new model is significantly more realistic** than a fixed 70% rate.

It will:
- Show higher fill rates in good markets (85-95%)
- Show lower fill rates in bad markets (30-50%)
- Help you identify which markets work best
- Give you confidence in paper trading results

**But remember:** Real trading will still differ due to timing, slippage, and market dynamics!

## Test It Now

```bash
cd c:/personal/polybot
.venv/Scripts/activate
python test_paper_trading.py --quick
```

Watch the fill probabilities and see how they vary by market! 📊
