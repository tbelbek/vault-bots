# Paper Trading Script for Polymarket

This paper trading script uses your spread-capture strategy with live Polymarket orderbook data to simulate trades without placing real orders.

## 📋 Overview

**Strategy**: Spread capture (market making)
- Buy at bid, sell at ask
- Capture the spread as profit
- No directional market risk

**Key Parameters**:
- Starting Capital: $50
- Min Spread: 1.2¢ (0.012)
- Position Size: 8% of capital
- Gas Fees: $0.01 per side
- Target: 500 trades

## 📁 Files

- **paper_trading.py** - Main paper trading script
- **test_paper_trading.py** - Test script to verify setup
- **polymarket-public-crypto-markets-regex-log-next4hrs.jsonl** - Market data with token IDs

## 🚀 Quick Start

### 1. Test Your Setup

First, verify everything is working:

```bash
python test_paper_trading.py
```

This will:
- ✓ Check that market data loads correctly
- ✓ Test orderbook API connections
- ✓ Verify the opportunity scanner works

### 2. Run a Quick Test (10 trades)

```bash
python test_paper_trading.py --quick
```

### 3. Run Full Paper Trading (500 trades)

```bash
python paper_trading.py
```

## 📊 What Gets Logged

### Console Output
Every trade shows:
```
  1. Bitcoin  UP   | Bid:0.5100 Ask:0.5240 Spread: 1.40¢ | $4.00 → 7.84sh | Profit:$+0.090 | Capital:$50.09
```

### Output Files

Two files are created after each run:

**1. JSON File** (`paper-trading-YYYYMMDD-HHMMSS.json`)
```json
{
  "test_info": {
    "start_time": "2026-02-06 11:30:00",
    "elapsed_seconds": 120.5,
    "markets_available": 67
  },
  "capital": {
    "initial": 50.0,
    "final": 75.23,
    "profit": 25.23,
    "roi_percent": 50.46
  },
  "performance": {
    "total_trades": 500,
    "wins": 498,
    "losses": 2,
    "win_rate_percent": 99.6,
    "avg_profit_per_trade": 0.0505,
    "avg_spread_cents": 1.45
  },
  "coin_distribution": {
    "Bitcoin": 125,
    "Ethereum": 130,
    "Solana": 120,
    "XRP": 125
  },
  "extrapolation": {
    "per_slot_20_trades": 1.01,
    "per_day_96_slots": 96.96,
    "per_month_30_days": 2908.80
  },
  "all_trades": [...]
}
```

**2. CSV File** (`paper-trading-YYYYMMDD-HHMMSS.csv`)
Importable into Excel/Google Sheets for analysis:
```
ID,Timestamp,Coin,Side,Bid,Ask,Spread,Spread_Cents,Position,Shares,Gross,Fees,Net_Profit,Capital
1,11:30:15.123,Bitcoin,UP,0.5100,0.5240,0.0140,1.40,4.00,7.84,0.110,0.02,0.090,50.09
...
```

## 🎯 Strategy Details

### How It Works

1. **Scan Markets**: Check orderbooks for all available crypto markets (BTC, ETH, SOL, XRP)

2. **Find Best Spread**:
   - Look at both UP and DOWN tokens for each market
   - Find the side with the largest spread
   - Must be ≥ 1.2¢ to trade

3. **Calculate Position**:
   - Position = 8% of current capital (minimum $0.50)
   - Shares = Position / Bid Price

4. **Simulate Trade**:
   - Buy shares at bid price
   - Immediately sell at ask price
   - Profit = (Ask - Bid) × Shares - Gas Fees

5. **Update Capital**: Add net profit to capital

### Risk Management

- **Position Sizing**: Only 8% of capital per trade
- **Max Position**: Never more than 50% of capital
- **Min Spread**: Won't trade spreads < 1.2¢
- **No Real Money**: Paper trading only - no actual orders placed

## 📈 Understanding Results

### Win Rate
- Wins = Profitable trades (spread > fees)
- Losses = Unprofitable trades (rare, only if spread collapses)
- Target: >95% win rate

### ROI Calculation
```
ROI% = (Final Capital - Initial Capital) / Initial Capital × 100
```

### Extrapolation
- **Per Slot**: 20 trades (one 15-minute market window)
- **Per Day**: 96 slots (24 hours × 4 markets/hour)
- **Per Month**: 30 days

**Important**: Extrapolations assume:
- Markets always available
- Spreads remain consistent
- No slippage or execution delays
- Real-world results will vary!

## 🔧 Customization

Edit these parameters in `paper_trading.py`:

```python
# Strategy Parameters
INITIAL_CAPITAL = 50.0        # Starting capital
MIN_SPREAD = 0.012            # Min 1.2¢ spread
POSITION_SIZE_PCT = 0.08      # 8% of capital
GAS_FEE = 0.01               # $0.01 per trade side
TARGET_TRADES = 500           # Number of trades to simulate
```

## ⚠️ Important Notes

### This is Paper Trading
- **No real orders** are placed
- **No real money** is at risk
- Used to validate strategy logic only

### Market Availability
- Markets must be active (between start and end times)
- Some markets may have no liquidity
- Spreads may be too tight (< 1.2¢) to trade

### Limitations
- Assumes perfect execution (no slippage)
- Assumes instant fills
- Doesn't account for:
  - Order book depth constraints
  - Price impact
  - Network delays
  - Market volatility
  - Competition from other traders

## 📚 Next Steps

After paper trading shows consistent profits:

1. **Analyze Results**: Review JSON/CSV files for patterns
2. **Optimize Parameters**: Adjust spread threshold, position sizing
3. **Test Different Timeframes**: Try different market windows
4. **Implement Live Trading**: Use `py_clob_client` order placement (requires wallet setup)

## 🐛 Troubleshooting

### "No opportunities found"
- Markets may not be active yet
- Try lowering `MIN_SPREAD` (but watch profitability!)
- Check that markets are within their trading window

### "Could not fetch orderbook"
- Market may be inactive
- Network connection issues
- Try a different market/token

### Slow execution
- Adjust `SLEEP_BETWEEN_TRADES` in `paper_trading.py`
- Reduce number of markets scanned in `find_best_opportunity()`

## 📞 Questions?

Check:
- `test-500-detailed.py` - Original strategy implementation
- `py_clob_client` docs - API documentation
- Market data file - Verify token IDs are correct

---

**Happy Paper Trading! 📊📈**
