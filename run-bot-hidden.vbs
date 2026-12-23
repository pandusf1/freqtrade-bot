Set shell = CreateObject("WScript.Shell")
shell.CurrentDirectory = "D:\CODING\freqtrade-bot"
shell.Run """D:\CODING\freqtrade-bot\.venv\Scripts\freqtrade.exe"" trade --config user_data/config.futures.json --strategy FuturesHybridV6 --logfile user_data/logs/freqtrade.log", 0, True
