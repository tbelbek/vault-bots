# Copy Trading Bot - Production Checklist

- Code review: no hardcoded secrets, narrow exception handling, no keys in logs
- Performance: confirm detection latency and order placement latency acceptable
- Crash/restart and API timeout handling in place
- Security: POLYMARKET_PRIVATE_KEY and POLYMARKET_PROXY_ADDRESS from env only
- Production config: set MAX_LOSS_PER_DAY, MAX_TRADES_PER_DAY, POSITION_SIZE_USD; use LOG_LEVEL DEBUG if needed
- Start with reduced capital; increase POSITION_SIZE_USD and target wallets gradually after validation
- Paper trade first with small POSITION_SIZE_USD (e.g. minimum that passes validation) and verify orders, positions, P&L, logs
