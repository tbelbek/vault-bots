# Polymarket 5-Minute Hedge Bot

Market-neutral hedging strategy for Polymarket's 5-minute binary markets (BTC/ETH/SOL/XRP).

## Strategy

1. **Entry**: Place dual limit orders (UP + DOWN) at configured max price
2. **Hedge**: When one side fills, ladder orders on opposite side
3. **Exit**: Sell when position reaches profit target (99¢) or market resolves
4. **Emergency**: Force hedge 30s before market end if unhedged

## Quick Start

### Prerequisites

- Python 3.10+
- Polymarket API credentials
- Polygon wallet with USDC

### Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Add your credentials to .env
nano .env
```

### Configuration

Edit `config_hedge_5min.yaml`:

```yaml
HEDGE_5MIN_ENTRY_MAX_PRICE: 0.47  # Max price for entry
HEDGE_5MIN_HEDGE_MAX_PRICE: 0.56  # Max price for hedge
HEDGE_5MIN_COST_TARGET: 0.97      # Target total cost
HEDGE_5MIN_POSITION_SIZE_USD: 10  # Position size
HEDGE_5MIN_TOKENS: ["BTC"]        # Target coins
```

### Run

```bash
python3 bot.py
```

Or with custom config:

```bash
python3 bot.py my_config.yaml
```

## File Structure

```
polybot/
├── bot.py                    # Main entry point
├── config_hedge_5min.yaml    # Configuration
├── requirements.txt          # Python dependencies
├── .env.example              # Environment template
├── modules/
│   ├── hedge_5min.py         # Core hedge strategy
│   ├── trading_engine.py     # Order placement
│   ├── position_manager.py   # Position tracking
│   ├── data_collector.py     # Market data
│   ├── safety.py             # Risk management
│   ├── order_check.py        # Order status
│   └── logger_config.py      # Logging setup
├── tests/
│   └── test_hedge_5min.py    # Unit tests
└── archived_2026-02-14/      # Archived copy trading code
```

## Risk Parameters

**Budget Limits:**
- `MAX_TRADE_BUDGET`: Max USD in open positions (default: 20)
- `MAX_TRADE_BUDGET_FLEXIBILITY`: Flexibility above budget (default: 3)

**Daily Limits:**
- `MAX_LOSS_PER_DAY`: Stop if daily loss exceeds (default: 40)
- `MAX_TRADES_PER_DAY`: Max trades per day (default: 500)

**Position Limits:**
- `MAX_CONCURRENT_POSITIONS`: Max open positions (default: 16)
- `HEDGE_5MIN_MAX_PARALLEL_MARKETS`: Max parallel markets (default: 4)

## Monitoring

Logs are written to `logs/bot.log`.

**Metrics logged every 50 iterations:**
- Pending pairs (entry orders waiting)
- Unhedged positions (waiting for hedge)
- Hedged positions (complete)
- Daily P&L
- Current balance

## Safety Features

1. **Entry limits**: Max price cap prevents overpaying
2. **Hedge limits**: Max hedge price ensures profitability
3. **Emergency hedge**: Auto-hedge before market expires
4. **Budget control**: Dynamic budget based on balance
5. **Daily limits**: Stop on excessive loss or trades

## Expected Performance

**Theoretical (paper trading):**
- Entry: UP @ 0.47 + DOWN @ 0.50 = 0.97 total cost
- Payout: 1.00 (one side resolves to 1.00)
- Gross profit: 0.03 per successful hedge
- Net profit: ~0.03 (maker orders = 0% fee)

**Real world (conservative):**
- Slippage: ~0.005 per trade
- Failed orders: ~10-15%
- Actual profit: ~0.02 per hedge
- Win rate: ~85-90%

## Troubleshooting

**Bot won't start:**
- Check `.env` credentials
- Verify `config_hedge_5min.yaml` exists
- Check logs for errors

**No trades:**
- Verify `HEDGE_5MIN_ENABLED: true`
- Check `HEDGE_5MIN_TOKENS` has coins
- Ensure sufficient balance

**Import errors:**
- Reinstall dependencies: `pip install -r requirements.txt`
- Check Python version: `python3 --version` (need 3.10+)

## Development

**Run tests:**
```bash
pytest tests/test_hedge_5min.py -v
```

**Enable debug logging:**
```yaml
LOG_LEVEL: DEBUG
```

## Archived Code

Previous copy trading code moved to `archived_2026-02-14/` for reference.

## License

Private - Not for redistribution

## Disclaimer

⚠️ **Use at your own risk**
- This bot trades real money
- Markets can be manipulated
- No guarantee of profit
- Test thoroughly before production
