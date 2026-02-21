# Position Management Guide

## Understanding Open Positions

### What Are Open Positions?

When you trade on Polymarket, positions represent shares you own in market outcomes:
- **Green/Positive positions**: The share price has gone UP since you bought
- **Red/Negative positions**: The share price has gone DOWN since you bought

### How the Bot Creates Positions

The bot's strategy:
1. **BUY** shares at a favorable price (inside the spread)
2. **SELL** those shares at a higher price to capture profit

However, if the SELL order doesn't fill within the wait time (120 seconds), you're left **holding shares**.

## ✨ NEW: Intelligent Position Management

The bot now **actively manages positions**! Instead of leaving them stuck, it:

### Monitors Positions Continuously
- Checks positions every 3 trades (configurable)
- Tracks profit/loss in real-time
- Calculates hold time for each position

### Closes Profitable Positions Automatically
- **Closes when profit >= $0.01 per share** (1 cent profit threshold)
- Sells at current market bid price (instant fill)
- Records as completed trade with realized profit

### Handles Losing Positions Intelligently
- **Keeps holding** if position is losing money
- Waits for price to recover
- **Force closes after 10 minutes** to prevent excessive holding

This means **you keep profitable positions and minimize losses**!

## Why Positions Don't Close

Your positions may not close because:

1. **Not enough liquidity**: Not enough buyers at your sell price
2. **Price moved against you**: Market moved and your sell price is now unattractive
3. **Too passive pricing**: Your sell order wasn't aggressive enough
4. **Market volatility**: Prices changed rapidly during the trade

## What Happens With Open Positions

### If Price Goes UP (Green)
- Your position shows profit
- But profit is **unrealized** until you sell
- The market outcome could still change

### If Price Goes DOWN (Red)
- Your position shows loss
- Loss is **unrealized** until you sell or market resolves
- You could hold and hope it recovers

### At Market Resolution
When the market resolves (outcome determined):
- **Winning shares** → Worth $1.00 each
- **Losing shares** → Worth $0.00

## Bot's Position Tracking

The bot now tracks open positions and reports them at the end:

```
WARNING: 2 OPEN POSITION(S)!

Position #1:
  Market: Bitcoin UP
  Shares: 6.89
  Entry price: $0.4301
  Current bid: $0.5200
  Unrealized P&L: $+0.62

Position #2:
  Market: Solana DOWN
  Shares: 5.50
  Entry price: $0.3001
  Current bid: $0.2800
  Unrealized P&L: $-0.11
```

## Closing Open Positions

### Option 1: Let Bot Close (Recommended for Quick Exit)
When the bot finishes, it will offer:
```
Close open positions now? (yes/no):
```

If you say **yes**, the bot will:
- Place sell orders at current bid price (market price)
- Should fill immediately (takes the existing buy order)
- May result in profit or loss depending on price movement

### Option 2: Manual Close on Polymarket
1. Go to https://polymarket.com/portfolio
2. Find your open positions
3. Click "Sell" on each position
4. Choose amount and price:
   - **Sell at bid**: Instant fill, becomes taker
   - **Sell between spread**: Wait for fill, stays maker

### Option 3: Hold Position
You can keep positions open:
- Monitor market developments
- Wait for better exit price
- Hold until market resolves
- Risk: market can move against you

## Best Practices

### During Bot Run
- Monitor for "WARNING: Still holding position!" messages
- Check your Polymarket portfolio occasionally
- Stop bot if too many positions accumulate

### After Bot Run
- Always review final position report
- Close positions quickly if you want to realize P&L
- Consider market outlook before holding

### Reducing Open Positions
To reduce likelihood of stuck positions:
1. Increase `AGGRESSION` constant (more aggressive pricing)
2. Increase `MAX_WAIT_TIME` (wait longer for fills)
3. Only trade high-liquidity markets
4. Use smaller position sizes on volatile markets

## Risk Management

### Current Settings
```python
POSITION_SIZE_USD = 3.0     # $3 per trade
MIN_ORDER_SIZE = 5.0        # Minimum 5 shares
MAX_WAIT_TIME = 120         # 2 minutes to fill
AGGRESSION = 0.002          # 0.2 cents into spread
```

### Position Limits
The bot doesn't currently limit total open positions. You should:
- Monitor your exposure
- Stop bot if positions accumulate
- Have a plan for stuck positions

## Example Scenarios

### Scenario 1: Successful Round Trip
```
1. BUY 6.89 shares @ $0.4301 → Position opened
2. Wait 45 seconds
3. SELL 6.89 shares @ $0.4399 → Position closed
   Net profit: $0.0675
```

### Scenario 2: Stuck Position → Auto Recovery (NEW!)
```
1. BUY 6.89 shares @ $0.4301 → Position opened
2. Wait 120 seconds (no buyers at $0.4399)
3. Cancel SELL order → Position remains OPEN
4. Bot continues trading other markets
5. After 3 trades, bot checks position:
   Current price: $0.4401 (profit: $0.0689)
6. Profit >= $0.01/share threshold → CLOSE AUTOMATICALLY
7. Sells at market bid: $0.4401
8. Position closed! Profit realized: $0.0689
```

### Scenario 3: Losing Position → Hold & Recovery
```
1. BUY 6.89 shares @ $0.4301 → Position opened
2. Wait 120 seconds (no buyers at $0.4399)
3. Price drops to $0.4100 (losing $0.14)
4. Bot checks: Still losing → KEEP HOLDING
5. Continue trading other markets
6. Price recovers to $0.4350 (profit: $0.034)
7. Profit >= $0.01/share → CLOSE AUTOMATICALLY
8. Net result: Small profit instead of loss!
```

### Scenario 4: Max Hold Time Reached
```
1. BUY 6.89 shares @ $0.4301 → Position opened
2. Price stays around $0.4200 (small loss)
3. Hold for 10 minutes (MAX_POSITION_HOLD_TIME)
4. Bot force closes at market: $0.4200
5. Small loss taken to free up capital: -$0.0696
```

## Checking Positions Manually

### On Polymarket Website
1. Visit https://polymarket.com/portfolio
2. See all positions with:
   - Current value
   - Unrealized P&L
   - Percentage gain/loss
3. Click any position to see market details

### Position Value Calculation
```
Unrealized P&L = (Current Price - Entry Price) × Shares

Example:
Entry: 6.89 shares @ $0.4301 = $2.96 spent
Current: $0.5200 per share
Value: 6.89 × $0.5200 = $3.58
Profit: $3.58 - $2.96 = $0.62
```

## What You'll See in the Logs

### When Position Opens
```
WARNING: SELL order did not fill in time - cancelling
CRITICAL: HOLDING OPEN POSITION!
Asset: Bitcoin UP
Shares: 6.89
Entry price: $0.4301
Position added to tracking - will monitor for profitable exit
```

### During Position Monitoring
```
================================================================================
CHECKING OPEN POSITIONS FOR PROFITABLE EXITS
================================================================================

Bitcoin UP:
  Entry: $0.4301 → Current: $0.4401
  Profit: $+0.0689 ($+0.0100/share)
  Holding: 245s
  → CLOSING: Profitable ($+0.0689)

CLOSING POSITION: Bitcoin UP
Shares to sell: 6.89
Selling at market bid: $0.4401
Order placed successfully: 0x...
✓ Position closed successfully!

✓ Closed 1 position(s)
```

### When Position Stays Open
```
Bitcoin UP:
  Entry: $0.4301 → Current: $0.4250
  Profit: $-0.0351 ($-0.0051/share)
  Holding: 123s
  → HOLDING: Waiting for profit (need $0.0100/share)

Still holding 1 position(s)
```

## Configuration

You can adjust position management by changing these constants in `real_trading_bot.py`:

```python
CLOSE_PROFIT_THRESHOLD = 0.01    # Close when profit >= 1 cent/share
MAX_POSITION_HOLD_TIME = 600     # Max 10 minutes to hold losing position
CHECK_POSITIONS_EVERY = 3        # Check positions every N trades
```

### Tuning Tips

**More aggressive closing** (take smaller profits):
```python
CLOSE_PROFIT_THRESHOLD = 0.005   # Close at 0.5 cent profit
CHECK_POSITIONS_EVERY = 1        # Check after every trade
```

**More patient holding** (wait for bigger profits):
```python
CLOSE_PROFIT_THRESHOLD = 0.02    # Wait for 2 cent profit
MAX_POSITION_HOLD_TIME = 1200    # Hold up to 20 minutes
```

## Summary

### Old Behavior (Manual)
- Position stuck → you close manually or hold indefinitely
- No automation
- Easy to forget positions
- Unrealized P&L sits idle

### New Behavior (Automatic) ✨
- Position stuck → bot monitors automatically
- Closes when profitable (>= 1 cent/share)
- Holds losing positions until recovery
- Force closes after max hold time
- All profits automatically realized

**Result**: More profits captured, fewer manual interventions, better capital efficiency!

## Questions?

If you see positions on Polymarket:
1. Check bot's final report for position details
2. Bot has likely already closed profitable ones
3. Remaining positions are either:
   - Too recent (not checked yet)
   - Still waiting for profit
   - Close them manually if you want immediate exit
4. Remember: bot will keep trying to close profitably
