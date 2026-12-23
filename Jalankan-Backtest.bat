@echo off
cd /d "%~dp0"
echo Mengunduh data historis Futures 730 hari / 2 tahun (timeframe 4h)...
.\.venv\Scripts\freqtrade.exe download-data --config user_data/config.futures.json --days 730 --timeframes 4h --trading-mode futures
echo.
echo Menjalankan backtest 2 tahun FuturesHybridV6 TF 4h (simulasi fee 0.055%%)...
.\.venv\Scripts\freqtrade.exe backtesting --config user_data/config.futures.json --strategy FuturesHybridV6 --timeframe 4h --fee 0.00055 --enable-protections
echo.
pause
