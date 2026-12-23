param(
    [string]$Action,
    [switch]$NoPause
)

$BotRoot = "D:\CODING\freqtrade-bot"
$VbsPath = Join-Path $BotRoot "run-bot-hidden.vbs"
$StartupVbs = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\FreqtradeFuturesBot.vbs"

function Test-BotPing {
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:8080/api/v1/ping" -TimeoutSec 2
        return ($r.status -eq "pong")
    } catch {
        return $false
    }
}

function Stop-Bot {
    Get-Process -Name freqtrade, wscript -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}

function Start-BotAndWait {
    if (Test-BotPing) {
        Write-Host "Bot sudah aktif!" -ForegroundColor Green
        return $true
    }
    Stop-Bot
    Start-Sleep -Seconds 1
    Start-Process -FilePath "wscript.exe" -ArgumentList "`"$VbsPath`"" -WorkingDirectory $BotRoot
    Write-Host "Menunggu bot & dashboard siap (maks 90 detik)..." -ForegroundColor Cyan
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 1
        if (Test-BotPing) {
            Write-Host "Bot SIAP!" -ForegroundColor Green
            return $true
        }
    }
    Write-Host "Bot masih loading atau gagal. Cek user_data\logs\freqtrade.log" -ForegroundColor Red
    return $false
}

function Wait-IfInteractive {
    if (-not $NoPause) {
        Write-Host ""
        Read-Host "Tekan Enter untuk menutup"
    }
}

switch ($Action) {
    "start" {
        Write-Host "Menyalakan bot Freqtrade (FuturesHybridV6 - 4h)..." -ForegroundColor Cyan
        Start-BotAndWait | Out-Null
        Write-Host ""
        Write-Host "=================================================" -ForegroundColor Cyan
        Write-Host " Dashboard : http://127.0.0.1:8080" -ForegroundColor Yellow
        Write-Host " Username  : pandu" -ForegroundColor Yellow
        Write-Host " Password  : <lihat password di user_data/config.futures.json>" -ForegroundColor Yellow
        Write-Host "=================================================" -ForegroundColor Cyan
        Wait-IfInteractive
    }
    "stop" {
        Write-Host "Menghentikan bot Freqtrade..." -ForegroundColor Yellow
        Stop-Bot
        Write-Host "Bot Freqtrade sudah dihentikan." -ForegroundColor Green
        Wait-IfInteractive
    }
    "dashboard" {
        if (-not (Test-BotPing)) {
            Write-Host "Bot belum nyala, menyalakan otomatis..." -ForegroundColor Yellow
            Start-BotAndWait | Out-Null
        }
        Start-Process "http://127.0.0.1:8080"
    }
    "autostart-on" {
        Write-Host "Mengaktifkan Auto-Start (Startup Folder)..." -ForegroundColor Cyan
        Copy-Item -Path $VbsPath -Destination $StartupVbs -Force
        Start-BotAndWait | Out-Null
        Write-Host "Auto-Start ON!" -ForegroundColor Green
        Write-Host "Dashboard : http://127.0.0.1:8080 (pandu / <lihat password di user_data/config.futures.json>)" -ForegroundColor Yellow
        Wait-IfInteractive
    }
    "autostart-off" {
        if (Test-Path $StartupVbs) {
            Remove-Item -Path $StartupVbs -Force
        }
        Write-Host "Auto-start DINONAKTIFKAN." -ForegroundColor Yellow
        Wait-IfInteractive
    }
    default {
        Write-Host "Action tidak dikenal: $Action" -ForegroundColor Red
        exit 1
    }
}
