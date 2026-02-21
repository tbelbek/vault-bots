# Real Trading Bot Setup Guide

## ⚠️ WARNING

**This bot trades with REAL MONEY!**

- Start with small amounts ($33-50)
- Test with 20 trades max
- Can lose money
- No guarantees of profit

## 📋 Requirements

### 1. Crypto Wallet

You need a wallet with:
- Private key access (MetaMask, etc.)
- USDC on **Polygon network**
- At least $50 USDC

### 2. Get Your Private Key

**MetaMask:**
1. Open MetaMask
2. Click account icon → Account Details
3. Click "Show Private Key"
4. Enter password
5. Copy private key (starts with 0x...)

**⚠️ NEVER share your private key!**

### 3. Fund Your Wallet

**Option A: Bridge USDC to Polygon**
1. Go to https://wallet.polygon.technology/polygon/bridge
2. Bridge USDC from Ethereum → Polygon
3. Wait for confirmation (~7 minutes)

**Option B: Buy on Exchange**
1. Buy USDC on exchange (Coinbase, Binance)
2. Withdraw to Polygon network
3. Use your wallet address

## 🚀 How to Run

### Step 1: Set Private Key (SECURE METHOD)

```bash
# Linux/Mac:
export POLYMARKET_PRIVATE_KEY='0xyour_private_key_here'

# Windows CMD:
set POLYMARKET_PRIVATE_KEY=0xyour_private_key_here

# Windows PowerShell:
$env:POLYMARKET_PRIVATE_KEY='0xyour_private_key_here'
```

### Step 2: Run the Bot

```bash
cd c:/personal/polybot
.venv/Scripts/activate
python real_trading_bot.py
```

### Step 3: Confirm

You'll see:
```
POLYMARKET REAL TRADING BOT
WARNING: This bot trades with REAL MONEY!

Max trades: 20
Position size: $2.00 per trade
Max loss: $10.00

Type 'START' to begin real trading:
```

Type **START** and press Enter.

## 📊 What It Does

### 1. **Places Maker Orders**
```
Market: Bitcoin UP/DOWN
Bid: $0.51, Ask: $0.53

Bot places:
  BUY limit: $0.5101 (better than best bid)
  Waits up to 60 seconds for fill
```

### 2. **Waits for Fill**
```
Waiting for BUY order to fill (max 60s)...
Checking every 2 seconds...
BUY order filled! Got 3.92 shares
```

### 3. **Sells Position**
```
Placing SELL order: 3.92 shares @ $0.5299
Waiting for SELL order to fill (max 60s)...
SELL order filled! Trade complete

Profit: $+0.0776
```

### 4. **Repeats**
- Continues until 20 trades completed
- Or max loss reached
- Or you press Ctrl+C

## 🛡️ Safety Features

### Built-in Limits:
- ✅ Max 20 trades
- ✅ $2 per trade (conservative)
- ✅ Stops if lose >$10
- ✅ 60 second timeout per order
- ✅ Auto-cancels unfilled orders
- ✅ Logs everything

### You Can Stop Anytime:
Press **Ctrl+C** to stop safely between trades

## 📈 Expected Results

### Best Case (70% fill rate):
```
20 trades attempted
14 completed (70% filled)
Avg profit: $0.05 per trade
Total: $0.70 profit
```

### Realistic Case (50% fill rate):
```
20 trades attempted
10 completed (50% filled)
Avg profit: $0.04 per trade
Total: $0.40 profit
```

### Worst Case:
```
Few orders fill
Tight spreads
Small loss or break-even
```

## 🔍 Monitoring

### During Trading:
```
[TRADE] Attempting TRADE: Bitcoin UP
Orderbook - Bid: $0.5100, Ask: $0.5300, Spread: 2.00c
Placing BUY order: 3.85 shares @ $0.5101
Order placed successfully: order_abc123
Waiting for BUY order to fill...
BUY order filled! Got 3.85 shares
Placing SELL order: 3.85 shares @ $0.5299
SELL order filled! Trade complete
Profit: $+0.0763

Progress: 1/20 trades completed
```

### Log File:
Everything saved to `real_trading.log`

## ❌ Common Issues

### "Insufficient balance"
- Need at least $4 USDC
- Check: Is USDC on **Polygon network**?

### "Order did not fill"
- Normal - some orders won't fill
- Bot auto-cancels and tries next

### "Failed to place order"
- Check internet connection
- Verify private key is correct
- Ensure USDC allowance is set

### "Still holding position"
- If SELL order doesn't fill
- Manually close on Polymarket.com
- Or wait for market to resolve

## 🎯 Best Practices

### Before Starting:
1. ✅ Test with paper trading first
2. ✅ Start with minimum ($33-50)
3. ✅ Check Polygon has USDC
4. ✅ Understand you can lose money

### While Running:
1. ✅ Monitor the output
2. ✅ Check log file for errors
3. ✅ Don't close terminal abruptly
4. ✅ Use Ctrl+C to stop safely

### After Trading:
1. ✅ Review results JSON file
2. ✅ Check final balance
3. ✅ Analyze what worked
4. ✅ Decide if profitable enough to continue

## 📊 Results Files

### real-trading-YYYYMMDD-HHMMSS.json
```json
{
  "starting_balance": 50.00,
  "final_balance": 50.75,
  "pnl": 0.75,
  "roi_percent": 1.5,
  "trades": [...]
}
```

### real_trading.log
Complete log of all actions, errors, API calls

## 🚨 REMEMBER

1. **This is real money** - can lose it all
2. **Start small** - $33-50 maximum
3. **It's experimental** - no guarantees
4. **Monitor closely** - don't leave unattended
5. **Paper trade first** - validate strategy works

## ❓ Questions?

**How much will I make?**
- Unknown - depends on market conditions
- Could profit $0.50-2.00 from 20 trades
- Could lose money if spreads disappear

**Is it safe?**
- Uses limit orders only (safer than market orders)
- Has stop-loss ($10 max)
- But still risk of loss

**Should I run it overnight?**
- **NO!** Monitor while running
- Markets can change quickly
- Orders might not fill as expected

**Can I scale up?**
- Only after proving profitability
- Test with 20 real trades first
- Then decide based on results

---

**Ready to start?** Make sure you've:
- [ ] Read this entire guide
- [ ] Funded wallet with USDC on Polygon
- [ ] Backed up private key securely
- [ ] Understand the risks
- [ ] Starting with small amount ($33-50)
