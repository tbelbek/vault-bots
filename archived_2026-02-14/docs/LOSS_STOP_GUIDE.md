# Loss Stop Monitoring Guide

## Window Settings

### Non-Hedged Markets (Aggressive)

```yaml
LOSS_STOP_WINDOW_15M: 240 # Start checking 4 minutes before end
LOSS_STOP_WINDOW_60M: 900 # Start checking 15 minutes before end
LOSS_STOP_CHECK_INTERVAL_15M: 60 # Check every 60 seconds
LOSS_STOP_CHECK_INTERVAL_60M: 120 # Check every 120 seconds
```

**When to use:** Directional positions where target didn't hedge.
Need faster exit to cut losses.

### Hedged Markets (Patient)

```yaml
LOSS_STOP_WINDOW_15M_HEDGED: 480 # Start checking 8 minutes before end (2x longer)
LOSS_STOP_WINDOW_60M_HEDGED: 1500 # Start checking 25 minutes before end (1.67x longer)
LOSS_STOP_CHECK_INTERVAL_15M_HEDGED: 60 # Check every 60 seconds
LOSS_STOP_CHECK_INTERVAL_60M_HEDGED: 180 # Check every 180 seconds
```

**When to use:** When target wallet hedged the market (bought
both sides). Less urgency since you're protected by opposite leg.

## Timeline Example: 15-Minute Market

**Market:** BTC price at 5:00 PM - Will it be above $95k?

- **Start:** 4:45 PM
- **End:** 5:00 PM (15 minutes duration)
- **Your entry:** 4:46 PM @ $0.45 (BTC UP)

### Non-Hedged Scenario

```
4:45 PM - Market starts
4:46 PM - You enter BTC UP @ $0.45
4:56 PM - [LOSS_CHECK_START] Monitoring begins (4 min before end = 240s)
         - Log: "LOSS_CHECK_START | pos=abc... type=15m hedged=no | rem=240s window=240s"
         - Stop level: $0.29 (65% of $0.45 entry)

4:57 PM - [Check 1] Price $0.42 (healthy, above $0.29)
         - Log: "LOSS_CHECK | pos=abc... | cur=0.42 (93.3%) stop=0.29 | HEALTHY"

4:58 PM - [Check 2] Price $0.40 (healthy)
         - Log: "LOSS_CHECK | pos=abc... | cur=0.40 (88.9%) stop=0.29 | HEALTHY"

4:59 PM - [Check 3] Price $0.38 (healthy)
         - No log (healthy and no previous bad samples)

5:00 PM - Market ends, position resolves
```

### Hedged Scenario (Target bought both UP and DOWN)

```
4:45 PM - Market starts
4:46 PM - Target: BUY BTC UP @ $0.45 → You copy
4:47 PM - Target: BUY BTC DOWN @ $0.53 → You copy (hedge)
4:52 PM - [LOSS_CHECK_START] Monitoring begins (8 min before end = 480s)
         - Log: "LOSS_CHECK_START | pos=abc... type=15m hedged=yes | rem=480s window=480s"
         - Stop level: $0.29
         - Note: Started 4 minutes EARLIER than non-hedged

4:53 PM - [Check 1] BTC UP price $0.25 (below stop!)
         - Log: "LOSS_CHECK | entry=0.45 cur=0.25 (55.6%) | sample=1/2 BAD"

4:54 PM - [Check 2] BTC UP price $0.23 (still below stop)
         - Log: "LOSS_CHECK | entry=0.45 cur=0.23 (51.1%) | sample=2/2 BAD"
         - Log: "Close abc...: loss stop triggered (2/2 bad checks)"
         - Action: SELL BTC UP position

         BTC DOWN likely winning (price approaching $0.96+)
         - Hedge protected you from total loss!
```

## Log Messages You'll See

### 1. Position Ping (Before Monitoring Window)

```
LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=600s (10.0min) |
monitoring starts in 360s | entry=0.45 cur=0.48 (106.7%)
```

**Means:** Position is healthy, not yet in monitoring window.
Will start monitoring when 4 min (240s) remaining. Logs every
60-180 seconds (based on check interval) to show position is
being tracked.

### 2. Position Ping (Non-Standard Duration)

```
LOSS_CHECK_PING | pos=xyz789 type=other duration=7200s rem=3600s |
entry=0.55 cur=0.58 (105.5%) | NO MONITORING (not 15m/60m market)
```

**Means:** Position is on a market that isn't 15m or 60m (e.g.,
2-hour, daily, or custom duration). Loss stop monitoring only
works on 15m and 60m markets. This position relies on
SELL_NEAR_HIGH and target sell tracking only.

### 3. Entering Monitoring Window

```
LOSS_CHECK_START | pos=abc123 type=15m hedged=no | rem=240s window=240s interval=60s |
entry=0.45 cur=0.42 stop=0.29
```

**Means:** Bot started monitoring this position (4 min remaining,
non-hedged)

### 4. Healthy Position (Above Stop Level)

```
LOSS_CHECK | pos=abc123 type=15m rem=180s | entry=0.45 cur=0.42 (93.3%) stop=0.29 | HEALTHY
```

**Means:** Price is good, no action needed. Currently at 93% of
entry, well above 65% stop level.

### 5. Position Deteriorating (BAD Sample)

```
LOSS_CHECK | pos=abc123 type=15m rem=120s | entry=0.45 cur=0.28 (62.2%) |
book: bid_sz=50 ask_sz=200 ratio=0.25 | sample=1/2 BAD
```

**Means:** Price dropped below stop level ($0.28 < $0.29) AND
orderbook weak (buyers only 25% of sellers). First bad sample,
needs 1 more to trigger exit.

### 6. Position Recovering

```
LOSS_CHECK | pos=abc123 type=15m rem=60s | entry=0.45 cur=0.32 (71.1%) |
book: bid_sz=150 ask_sz=100 ratio=1.50 | RECOVERED (was 1/2)
```

**Means:** Price still low but orderbook shows strong buying.
Reset bad sample counter.

### 7. Loss Stop Triggered

```
Close abc123: loss stop triggered (type=15m | 2/2 bad checks |
entry=0.45 current=0.27 (60.0%) | ratio=0.18)
```

**Means:** 2 consecutive bad checks confirmed. Selling position
at current price $0.27 (40% loss).

### 8. Outside Monitoring Window (Old Debug Log - Deprecated)

```
LOSS_CHECK | pos=abc123 type=15m rem=300s | outside monitoring window (240s)
```

**Means:** Position not yet in danger zone. Will start checking
when 4 min remaining.

## Monitoring Window Comparison

| Market Type    | Non-Hedged  | Hedged      | Difference             |
| -------------- | ----------- | ----------- | ---------------------- |
| 15m market     | Last 4 min  | Last 8 min  | 2x longer              |
| 60m market     | Last 15 min | Last 25 min | 1.67x longer           |
| Check interval | 60s / 120s  | 60s / 180s  | Slightly less frequent |

## Why Different Windows?

### Non-Hedged (Shorter Window)

- **Full directional risk** - if it goes wrong, you lose
- **Urgency** - need to exit quickly to minimize losses
- **Example:** You only bought BTC UP. If it drops, you're losing
  money every second.

### Hedged (Longer Window)

- **Protected position** - you own both UP and DOWN
- **Less urgency** - if UP loses, DOWN is probably winning
- **More patience** - can wait for recovery since net risk is
  lower
- **Example:** You bought BTC UP @ $0.45 and BTC DOWN @ $0.53.
  Total cost $0.98. Even if UP goes to $0, you still have DOWN
  (likely $1.00). Max loss is $0.98 + fees, capped.

## Your Current Settings (After Changes)

```yaml
LOSS_STOP_FACTOR: 0.65 # Exit when price drops to 65% of entry (35% loss)
LOSS_STOP_MIN_SAMPLES: 2 # Need 2 consecutive bad checks to trigger

# Non-hedged (aggressive)
LOSS_STOP_WINDOW_15M: 240 # Monitor last 4 min
LOSS_STOP_WINDOW_60M: 900 # Monitor last 15 min

# Hedged (patient)
LOSS_STOP_WINDOW_15M_HEDGED: 480 # Monitor last 8 min (more time to recover)
LOSS_STOP_WINDOW_60M_HEDGED: 1500 # Monitor last 25 min (more time to recover)
```

**Effect:** Fast loss cutting (35% max loss) with hedged
positions getting more time to recover.

## Tuning Recommendations

### If you're seeing too many false exits (selling winners early):

```yaml
LOSS_STOP_MIN_SAMPLES: 3 # Require 3 bad checks instead of 2
LOSS_STOP_MAX_BID_ASK_RATIO: 0.2 # Stricter orderbook weakness requirement
```

### If you're taking losses that are too deep:

```yaml
LOSS_STOP_FACTOR: 0.70 # Exit at 30% loss instead of 35%
LOSS_STOP_MIN_SAMPLES: 1 # Exit immediately on first bad check
```

### If hedged positions need even more patience:

```yaml
LOSS_STOP_WINDOW_15M_HEDGED: 600 # Monitor last 10 min (instead of 8)
LOSS_STOP_WINDOW_60M_HEDGED: 1800 # Monitor last 30 min (instead of 25)
```

## Sample Log Sequence (Complete Trade with Pings)

```
[4:46 PM] COPY OUR | id=abc123 side=BUY size=11.1 price=0.45 | BTC UP 5pm
[4:47 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=780s (13.0min) | monitoring starts in 540s | entry=0.45 cur=0.46 (102.2%)
[4:48 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=720s (12.0min) | monitoring starts in 480s | entry=0.45 cur=0.48 (106.7%)
[4:49 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=660s (11.0min) | monitoring starts in 420s | entry=0.45 cur=0.52 (115.6%)
[4:50 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=600s (10.0min) | monitoring starts in 360s | entry=0.45 cur=0.55 (122.2%)
[4:51 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=540s (9.0min) | monitoring starts in 300s | entry=0.45 cur=0.58 (128.9%)
[4:52 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=480s (8.0min) | monitoring starts in 240s | entry=0.45 cur=0.62 (137.8%)
[4:53 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=420s (7.0min) | monitoring starts in 180s | entry=0.45 cur=0.68 (151.1%)
[4:54 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=360s (6.0min) | monitoring starts in 120s | entry=0.45 cur=0.75 (166.7%)
[4:55 PM] LOSS_CHECK_PING | pos=abc123 type=15m hedged=no | rem=300s (5.0min) | monitoring starts in 60s | entry=0.45 cur=0.82 (182.2%)
[4:56 PM] LOSS_CHECK_START | pos=abc123 type=15m hedged=no | rem=240s window=240s interval=60s | entry=0.45 cur=0.88 stop=0.29
[4:57 PM] LOSS_CHECK | pos=abc123 | rem=180s | cur=0.92 (204.4%) stop=0.29 | HEALTHY
[4:58 PM] Close abc123: sell near high (price 0.96 >= 0.96)
[4:58 PM] Closed abc123 | Buy: $0.45 -> Sell: $0.96 | P&L: $+5.33 (107.1%)
```

**Result:** Position tracked from entry through entire lifecycle.
Steady price appreciation visible in pings. Entered monitoring
window at 4:56 PM, hit profit target at 4:58 PM before any loss
stop checks needed.
