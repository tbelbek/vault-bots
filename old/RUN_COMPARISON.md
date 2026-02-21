# How to Compare MAKER vs TAKER

## Quick Manual Comparison

### Step 1: Run MAKER mode (default)

Open `paper_trading.py` and ensure line ~27 says:
```python
TRADING_MODE = 'maker'  # Set to 'maker' for better profitability
```

Then run:
```bash
cd c:/personal/polybot
.venv/Scripts/activate
python test_paper_trading.py --quick
```

**Save the results:**
- Note the final profit
- Note the ROI%
- Note total fees paid

### Step 2: Run TAKER mode

Open `paper_trading.py` and change line ~27 to:
```python
TRADING_MODE = 'taker'  # Set to 'maker' for better profitability
```

Then run:
```bash
python test_paper_trading.py --quick
```

**Compare the results:**
- Which mode made more profit?
- How much in fees did each pay?
- What was the difference in ROI?

## Expected Results

### MAKER Mode:
- Profit: **Positive** (likely $5-20 for 10 trades)
- Fees: **$0.00**
- Win rate: **High** (>80%)
- Min spread needed: **0.5¢**

### TAKER Mode:
- Profit: **Negative or tiny** (likely -$5 to +$2 for 10 trades)
- Fees: **High** ($5-15)
- Win rate: **Low** (<30% - most spreads too small)
- Min spread needed: **4.0¢**

## The Difference

**MAKER**: You place limit orders and wait. No fees. Almost any spread works.

**TAKER**: You take existing orders instantly. Heavy fees. Need huge spreads to profit.

**Bottom line**: Strategy only works as MAKER!
