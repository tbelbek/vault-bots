# Updated Real Trading Setup (Aligned with Official API)

## ✅ What Changed

The bot now follows the **official Polymarket API documentation** exactly:

1. ✅ Derives API credentials from private key
2. ✅ Uses proper signature type (EOA = 0)
3. ✅ Includes funder address
4. ✅ Fetches market tick_size and neg_risk
5. ✅ Uses `create_and_post_order()` method

## 📋 Requirements

### 1. Install Dependencies

```bash
cd c:/personal/polybot
.venv/Scripts/activate
pip install py-clob-client eth-account
```

### 2. Get Your Private Key

**From MetaMask:**
1. Open MetaMask extension
2. Click account icon (top right)
3. Account Details → Show Private Key
4. Enter password
5. Copy key (starts with `0x...`)

**⚠️ NEVER share this key!**

### 3. Fund Wallet with USDC

You need **USDC on Polygon network**:

**Option A: Bridge from Ethereum**
- Use https://wallet.polygon.technology/polygon/bridge
- Bridge USDC to Polygon (~7 min)

**Option B: Buy on Exchange**
- Buy USDC on Coinbase/Binance
- Withdraw to **Polygon network**
- Use your wallet address

**Verify Balance:**
Go to https://polygonscan.com/
Enter your wallet address
Check "USDC" token balance

## 🚀 Running the Bot

### Step 1: Set Private Key

**Linux/Mac:**
```bash
export POLYMARKET_PRIVATE_KEY='0xyour_private_key_here'
```

**Windows PowerShell:**
```powershell
$env:POLYMARKET_PRIVATE_KEY='0xyour_private_key_here'
```

**Windows CMD:**
```cmd
set POLYMARKET_PRIVATE_KEY=0xyour_private_key_here
```

### Step 2: Run Bot

```bash
cd c:/personal/polybot
.venv/Scripts/activate
python real_trading_bot.py
```

### Step 3: Confirm

```
POLYMARKET REAL TRADING BOT
WARNING: This bot trades with REAL MONEY!

Type 'START' to begin real trading: START
```

Type **START** and press Enter.

## 📊 Authentication Flow (What Happens)

### Step 1: Initialize Client
```
Step 1: Initializing client with private key...
```

### Step 2: Derive API Credentials
```
Step 2: Deriving API credentials...
API credentials obtained successfully
```

This creates:
- API Key
- Secret
- Passphrase

### Step 3: Get Wallet Address
```
Step 3: Getting wallet address...
Wallet address: 0xYourAddressHere
```

### Step 4: Full Authentication
```
Step 4: Reinitializing with full authentication...
Connected to Polymarket with authenticated wallet
```

Client now has:
- ✅ Private key
- ✅ API credentials
- ✅ Signature type (0 = EOA)
- ✅ Funder address

### Step 5: Check Balance
```
Current balance: $33.00 USDC
```

### Step 6: Start Trading
```
ATTEMPTING TRADE: Bitcoin UP
Orderbook - Bid: $0.5100, Ask: $0.5300

Placing BUY order: 3.85 shares @ $0.5101
Order placed successfully: abc123...
Waiting for BUY order to fill...
```

## 🔍 Order Placement Details

### What the Bot Does:

1. **Fetches Market Info**
```python
market_info = get_market_info(token_id)
# Returns: {'tick_size': '0.01', 'neg_risk': False}
```

2. **Creates Order Args**
```python
OrderArgs(
  token_id="123...",
  price=0.5101,
  size=3.85,
  side=BUY  # or SELL
)
```

3. **Posts Order with Options**
```python
client.create_and_post_order(
  order_args,
  options={
    'tick_size': '0.01',
    'neg_risk': False
  },
  order_type=OrderType.GTC
)
```

4. **Gets Order ID**
```python
orderID = "abc123..."
```

## ⚠️ Common Issues

### "Failed to initialize client"

**Check:**
- Private key starts with `0x`
- Private key is for correct wallet
- Internet connection works

### "Insufficient balance"

**Check:**
- USDC is on **Polygon network** (not Ethereum!)
- Balance > $4 USDC minimum
- Check on https://polygonscan.com/

### "Order placement failed"

**Possible causes:**
1. **Insufficient allowance** - Run this once:
```python
# Set USDC allowance for Polymarket
client.update_balance_allowance({'allowance': '1000'})
```

2. **Invalid price** - Must match tick_size (usually $0.01 increments)

3. **Invalid size** - Check minimum order size for market

### "API credentials error"

**Try:**
```bash
# Remove cached credentials
rm -f ~/.polymarket/credentials.json

# Run bot again (will regenerate)
python real_trading_bot.py
```

## 🎯 Testing Strategy

### Phase 1: Verify Connection (No Trading)
```bash
# Check balance only
python -c "
from py_clob_client.client import ClobClient
import os

client = ClobClient(
    'https://clob.polymarket.com',
    key=os.getenv('POLYMARKET_PRIVATE_KEY'),
    chain_id=137
)
creds = client.create_or_derive_api_creds()
print('✓ API credentials created')

balance = client.get_balance_allowance()
print(f'Balance: {balance}')
"
```

### Phase 2: Single Test Order
Modify `real_trading_bot.py`:
```python
MAX_TRADES = 1  # Just 1 trade
```

Run and verify:
- Order places successfully
- Order fills (or times out)
- Capital updates correctly

### Phase 3: Small Test (5 trades)
```python
MAX_TRADES = 5
```

### Phase 4: Full Test (20 trades)
```python
MAX_TRADES = 20
```

## 📈 Expected Results

### First Run (20 trades):
- **Fill rate**: 40-60% (some orders won't fill)
- **Completed trades**: 8-12 trades
- **Profit**: $0.30-1.50 total
- **Duration**: 30-60 minutes

### Why Some Orders Don't Fill:
- Spread narrows before fill
- Market becomes inactive
- Better prices appear (you get jumped)
- Market ends

**This is normal!** Maker orders don't always fill.

## 🛡️ Safety Checklist

Before running with real money:

- [ ] ✅ Tested with paper trading first
- [ ] ✅ Paper trading showed profits
- [ ] ✅ Private key backed up securely
- [ ] ✅ USDC on Polygon network (verified)
- [ ] ✅ Starting with small amount ($33-50)
- [ ] ✅ Understand you can lose money
- [ ] ✅ Won't leave bot unattended
- [ ] ✅ Know how to stop (Ctrl+C)

## 📞 Support

**If you get stuck:**

1. Check the log file: `real_trading.log`
2. Verify wallet on https://polygonscan.com/
3. Check Polymarket.com (can see orders there)
4. Review official docs: https://docs.polymarket.com/

**Still stuck?**
- Check GitHub issues: https://github.com/Polymarket/py-clob-client/issues
- Join Polymarket Discord

---

**Source:** This guide follows the official Polymarket documentation:
- [Quickstart: First Order](https://docs.polymarket.com/quickstart/first-order)
- [Python CLOB Client](https://github.com/Polymarket/py-clob-client)
