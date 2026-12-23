# Freqtrade Futures 1x Trading Bot (Long & Short) + FreqUI Dashboard

Lokasi proyek: `D:\CODING\freqtrade-bot`

Proyek bot trading kripto **Futures 1x (Isolated, Long & Short)** menggunakan [Freqtrade](https://github.com/freqtrade/freqtrade) dalam mode **Dry-Run** (uang virtual **1000 USDT**), memakai strategi **`FuturesHybridV6`** (Dual-Sleeve `4h`: Momentum RS Donchian Breakout + Mean-Reversion RS Dislocation, **15 pair likuid**, `max_open_trades: 5`) dan dashboard web **FreqUI**. (`FuturesHybridV5.py` tetap disimpan sebagai cadangan.)

> **Catatan Exchange:** Konfigurasi aktif (`user_data/config.futures.json`) memakai **Gate.io (`"gate"`)** karena `binance`, `okx`, `bybit`, dan `kraken` terblokir DNS ISP lokal. Jika kamu memakai VPN/DNS lain dan siap pindah ke **Bybit**, gunakan template `user_data/config.bybit.futures.example.json`.

---

## Cara Pakai (Tinggal Klik 2x di File Explorer)

- **`Buka-Dashboard.bat`** — Langsung membuka dashboard monitoring FreqUI di browser (`http://127.0.0.1:8080`).
- **`Nyalakan-Bot.bat`** — Menyalakan bot di background.
- **`Matikan-Bot.bat`** — Menghentikan bot yang sedang berjalan.
- **`AutoStart-ON.bat`** — Mengaktifkan nyala otomatis saat login Windows.
- **`AutoStart-OFF.bat`** — Menonaktifkan nyala otomatis saat login Windows.
- **`Jalankan-Backtest.bat`** — Mengunduh data 730 hari (2 tahun) terbaru & menjalankan uji backtest `FuturesHybridV6` (`4h`).

---

## Akses Dashboard Monitoring (FreqUI)

- **URL:** `http://127.0.0.1:8080`
- **Username:** `pandu`
- **Password:** `<lihat password di user_data/config.futures.json>`

---

## Cara Pindah ke Bybit (Nanti Saat Siap)

1. Salin `user_data/config.bybit.futures.example.json` menjadi `user_data/config.futures.json`.
2. Pastikan jaringan/VPN bisa mengakses `api.bybit.com`.
3. Tetap uji dalam mode `"dry_run": true` terlebih dahulu.
4. Saat siap *live* dengan modal kecil:
   - Buat **API Key** di Bybit dengan izin **Contract / Derivatives Trade saja** — **JANGAN pernah aktifkan izin Withdraw**.
   - Isi `"key"` dan `"secret"` di config, lalu ubah `"dry_run": false`.
