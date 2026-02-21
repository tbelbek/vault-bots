# Auto Market Fetching - Integrated

Both trading bots now **automatically fetch fresh markets** before starting!

## ✅ What Changed

### Before (Manual):
```bash
# Step 1: Fetch markets manually
python polymarket-public-scheduled.py --once

# Step 2: Run trading bot
python paper_trading.py
```

### After (Automatic):
```bash
# Just run the bot - markets auto-fetch!
python paper_trading.py
```

## 🔄 How It Works

### 1. **Auto-Fetch on Startup**

When you start either bot:
```python
bot = PaperTradingBot()  # Automatically fetches fresh markets!
```

The bot:
1. Calls the market fetcher script
2. Gets next 30 minutes of markets
3. Loads them into memory
4. Starts trading

### 2. **Auto-Refresh Every 30 Minutes**

During long runs:
```
10:00 - Bot starts, fetches markets (10:00-10:30)
10:30 - Auto-refreshes markets (10:30-11:00)
11:00 - Auto-refreshes markets (11:00-11:30)
...
```

You see in console:
```
[REFRESH] Refreshing markets (30 min elapsed)...
[REFRESH] Loaded 8 fresh markets
```

## 📊 What You'll See

### Paper Trading Bot:
```
PAPER TRADING SIMULATION
Starting Capital: $33.00
Trading Mode: MAKER
Markets Available: 8
Auto-refresh: Markets updated at startup  <-- NEW!
Started: 2026-02-06 10:00:00

[FETCH] Fetching fresh markets...           <-- NEW!
[FETCH] Successfully fetched fresh markets  <-- NEW!

  1. Bitcoin  UP   [MAKER] | ...
```

### Real Trading Bot:
```
REAL TRADING BOT - STARTING
Max trades: 20
Markets available: 8
Auto-refresh: Markets updated at startup and every 30 min  <-- NEW!

Fetching fresh markets for next 30 minutes...  <-- NEW!
Successfully fetched fresh markets              <-- NEW!

Starting balance: $33.00 USDC
```

## ⚙️ Configuration

### Disable Auto-Fetch (Optional)

If you want to manually manage markets:

```python
# Paper trading
bot = PaperTradingBot(auto_fetch_markets=False)

# Real trading
bot = RealTradingBot(private_key, auto_fetch_markets=False)
```

Then fetch manually:
```bash
python polymarket-public-scheduled.py --once
```

### Adjust Refresh Interval

In the bot files, change:
```python
# Refresh every 30 minutes (default)
if (datetime.now() - last_market_refresh).seconds > 1800:

# Refresh every 15 minutes
if (datetime.now() - last_market_refresh).seconds > 900:

# Refresh every hour
if (datetime.now() - last_market_refresh).seconds > 3600:
```

## 🎯 Benefits

### ✅ Always Fresh Markets
- No expired markets
- Always trading next 30 minutes
- Auto-discards old markets

### ✅ No Manual Work
- Don't need to run fetcher separately
- Don't need to schedule it
- Just run the bot

### ✅ Long-Running Bots
- Can run for hours
- Markets auto-refresh
- Never runs out of opportunities

## ⚠️ Important Notes

### First Run Takes Longer
```
First time: ~20-30 seconds (fetching markets)
After that: Instant (uses cached cursors)
```

### If Fetch Fails
```
[FETCH] Failed to fetch markets: Connection error
[FETCH] Continuing with existing markets file...
```

The bot will:
1. Try to fetch fresh markets
2. If fails, use existing market file
3. Continue trading (graceful fallback)

### Markets File Location
```
c:/personal/polybot/polymarket-public-crypto-markets-regex-log-next4hrs.jsonl
```

Always contains **next 30 minutes** of markets.

## 📋 Quick Start

### Paper Trading:
```bash
cd c:/personal/polybot
.venv/Scripts/activate
python test_paper_trading.py --quick
```

Markets auto-fetch, you're ready to trade!

### Real Trading:
```bash
python real_trading_bot.py
```

Markets auto-fetch, wallet connects, trading starts!

## 🔧 Troubleshooting

### "Markets file not found"
If auto-fetch fails and no existing file:
```bash
# Manually fetch once
python polymarket-public-scheduled.py --once

# Then run bot
python paper_trading.py
```

### "Market fetch timed out"
Network slow or Polymarket API slow:
```
- Bot continues with existing markets
- Try running fetcher manually
- Check internet connection
```

### Want to see fetch details?
```bash
# Run fetcher manually to see output
python polymarket-public-scheduled.py --once
```

## 🎯 Recommended Setup

**For quick tests (10-50 trades):**
```bash
# Just run the bot - auto-fetch handles it
python test_paper_trading.py --quick
```

**For long runs (hours/days):**
```bash
# Bot auto-refreshes every 30 min
python paper_trading.py
```

**For maximum control:**
```bash
# Terminal 1: Keep markets updated every hour
python polymarket-public-scheduled.py

# Terminal 2: Run bot with auto-fetch disabled
python paper_trading.py  # (modify code: auto_fetch_markets=False)
```

---

**Bottom line:** Just run the bot - markets are handled automatically! 🎯
