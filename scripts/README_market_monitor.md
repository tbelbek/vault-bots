# 5-Minute BTC Market Monitor

Polymarket'teki 5-dakikalık BTC markets için orderbook depth ve Chainlink BTC price'ı loglayan script.

## Kullanım

### Tek Seferlik Test
```bash
cd /home/tughan/clawd/polybot
source venv/bin/activate
python scripts/market_monitor.py --once
```

### Sürekli Monitoring (her 30 saniye)
```bash
python scripts/market_monitor.py --interval 30
```

### Custom Output Path
```bash
python scripts/market_monitor.py --output data/btc_5m_snapshots.csv
```

## Log Formatı (CSV)

Her satır bir market snapshot'ı:

| Alan | Açıklama |
|------|----------|
| `timestamp` | Log zamanı (ISO 8601, UTC) |
| `window_start` | Market başlangıç timestamp (Unix) |
| `window_end` | Market bitiş timestamp (Unix) |
| `slug` | Market slug (btc-updown-5m-TIMESTAMP) |
| `up_bid` | UP token en iyi bid price |
| `up_bid_size` | UP token en iyi bid size |
| `up_ask` | UP token en iyi ask price |
| `up_ask_size` | UP token en iyi ask size |
| `up_spread` | UP token spread (ask - bid) |
| `down_bid` | DOWN token en iyi bid price |
| `down_bid_size` | DOWN token en iyi bid size |
| `down_ask` | DOWN token en iyi ask price |
| `down_ask_size` | DOWN token en iyi ask size |
| `down_spread` | DOWN token spread (ask - bid) |
| `combined_cost` | Entry cost (up_ask + down_ask) |
| `btc_price` | Chainlink BTC/USD price |

## Örnek Output

```csv
timestamp,window_start,window_end,slug,up_bid,up_bid_size,up_ask,up_ask_size,up_spread,down_bid,down_bid_size,down_ask,down_ask_size,down_spread,combined_cost,btc_price
2026-02-14T20:45:34.556047+00:00,1771101900,1771102200,btc-updown-5m-1771101900,0.01,7414.92,0.99,7661.48,0.98,0.01,7661.48,0.99,7414.92,0.98,1.98,69946.27
```

## Market Slug Yapısı

5-dakikalık window'lar:
- Window başlangıçları: 0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55 dakika
- Slug format: `btc-updown-5m-{window_start_timestamp}`

Örnek:
- 21:45 → `btc-updown-5m-1771101900` (window: 21:45-21:50)
- 21:50 → `btc-updown-5m-1771102200` (window: 21:50-21:55)

## API Endpoints

- **Market bilgisi:** `https://gamma-api.polymarket.com/markets?slug={slug}`
- **Orderbook:** `https://clob.polymarket.com/book?token_id={token_id}`
- **Chainlink BTC:** `https://min-api.cryptocompare.com/data/price?fsym=BTC&tsyms=USD`

## Notlar

- Script en yakın 3 window'u takip eder (current + next 2)
- Her window sadece 1 kez loglanır (duplicate önlenir)
- Spread > 0.10 olan marketler normal kabul edilir (erken window'lar için)
- CSV dosyası yoksa otomatik oluşturulur, varsa append edilir

## Analiz İçin

CSV'yi analiz etmek için:

```python
import pandas as pd

df = pd.read_csv('logs/market_data.csv')

# Spread analizi
print(df[['slug', 'up_spread', 'down_spread', 'combined_cost']].head())

# BTC price ile spread korelasyonu
print(df[['btc_price', 'combined_cost']].corr())

# En dar spread
print(df.nsmallest(10, 'combined_cost'))
```

## Background'da Çalıştırma

```bash
nohup python scripts/market_monitor.py --interval 30 > logs/monitor.log 2>&1 &
```

Durdurmak için:
```bash
pkill -f market_monitor.py
```
