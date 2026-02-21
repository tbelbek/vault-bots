# 5-Min Hedge Refactoring Plan

## Kod Yapısı Analizi ✅

### Bot.py Ana Logic
1. `run()` method config'e göre mode seçer
2. `HEDGE_5MIN_ENABLED=true` ve `COPY_TRADING_ENABLED=false` → `_run_hedge_5min_mode()`
3. Sonsuz loop: market scan → pending check → hedge evaluate → exit conditions

### Hedge 5min Tracking
- `HedgePair`: Entry orders (UP + DOWN bekliyor)
- `UnhedgedPosition`: İlk leg doldu, hedge bekliyor
- `position_manager.positions`: Hedge doldu, exit bekleniyor

---

## GEREKLİ Dosyalar (Korunacak)

### Core Modules
- **bot.py** - Ana entry point (sadeleştirilecek)
- **modules/hedge_5min.py** - Hedge stratejisi ⭐
- **modules/trading_engine.py** - Limit order placement
- **modules/data_collector.py** - Market data, balance
- **modules/order_check.py** - Order status kontrolü
- **modules/safety.py** - Risk management
- **modules/logger_config.py** - Logging
- **modules/__init__.py** - Module init

### Position Management (incelenecek)
- **modules/position_manager.py** - Hem copy hem hedge için, sadeleştirilebilir mi?

### Config & Requirements
- **config_copy_trading.yaml** - Config (sadeleştirilecek)
- **requirements.txt** - Dependencies
- **.env.example** - Template

### Other
- **data/** - Price data klasörü
- **logs/** - Log klasörü
- **docs/** - Sadece hedge ile ilgili dökümanlar

---

## GEREKSIZ Dosyalar (Arşivlenecek)

### Modules (Copy Trading)
- modules/btc_price_sources.py (momentum için)
- modules/event_monitor.py (momentum için)
- modules/hedge_detector.py (copy trading)
- modules/signal_trader.py (copy trading)
- modules/short_area.py (short area strategy)
- modules/validators.py (copy trading)

### Klasörler
- **experiments/** - Enhanced prediction (tümü)
- **old/** - Eski dosyalar (tümü)
- **analyze/** - Analysis scripts (tümü)
- **scripts/** - Utility scripts (tümü)
- **tests/** - Testler (sadece test_hedge_5min.py kalabilir)

### State Files
- leaderboard_cache.json
- leaderboard_roi_results.txt
- orders_state.json
- positions_state.json
- scan_once_output.txt
- wallet high roi.txt

### Docs (Copy Trading)
- docs/COPY_TRADING_*.md
- docs/LOSS_STOP_GUIDE.md
- docs/pbot1_*.md
- docs/polymarket_pbot1_data.md
- docs/hedge_skip_comparison.md

---

## REFACTORING ADIMLARI

### 1. Arşivleme
```bash
mkdir archived_2026-02-14
mv [gereksiz_dosyalar] archived_2026-02-14/
```

### 2. bot.py Sadeleştirme
- Sadece hedge_5min import'larını bırak
- Copy trading, momentum, short-area kodlarını çıkar
- _run_hedge_5min_mode() dışındaki run method'larını sil

### 3. Config Sadeleştirme
- config_copy_trading.yaml → config_hedge_5min.yaml
- Sadece HEDGE_5MIN_* parametrelerini bırak
- Copy trading parametrelerini çıkar

### 4. position_manager.py İnceleme
- Hedge için gereksiz copy trading logic var mı kontrol et
- Varsa sadeleştir veya hedge-specific version oluştur

### 5. trading_engine.py İnceleme
- CopyTradingEngine ismi yanıltıcı
- Sadece limit order placement kullanılıyor, rename et?

### 6. Test & Doğrulama
- Import error'ları kontrol et
- Config yükleme test et
- Bot başlatma test et (dry-run)

---

## NOT
- Her adımda git diff kontrol et
- Dosya taşımadan önce yedek al
- Import error'larını düzelt
- Config parametrelerini doğrula
