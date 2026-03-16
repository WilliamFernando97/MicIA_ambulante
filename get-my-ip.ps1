$raw = ipconfig | Out-String

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "   MicIA - IPs disponibles en esta maquina  " -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

$adapters = @()
$currentAdapter = $null

foreach ($line in ($raw -split "`r?`n")) {
    if ($line -match '^(\S.+):$') {
        $currentAdapter = $Matches[1]
    }
    if ($line -match 'IPv4.*:\s*([\d.]+)') {
        $ip = $Matches[1]
        if ($ip -ne '127.0.0.1') {
            $adapters += [PSCustomObject]@{ Adapter = $currentAdapter; IP = $ip }
        }
    }
}

$idx = 1
foreach ($a in $adapters) {
    $isWifi = $a.Adapter -match 'Wi-Fi|Wireless|WLAN'
    $isEth  = $a.Adapter -match 'Ethernet|LAN'
    $tag = if ($isWifi) { "[WiFi]" } elseif ($isEth) { "[LAN]" } else { "[Other]" }
    $color = if ($isWifi) { "Green" } elseif ($isEth) { "Yellow" } else { "Gray" }

    Write-Host ("  {0}. {1,-8} {2,-18} ({3})" -f $idx, $tag, $a.IP, $a.Adapter) -ForegroundColor $color
    $idx++
}

Write-Host ""
Write-Host "--------------------------------------------" -ForegroundColor DarkGray

$best = $adapters | Where-Object { $_.Adapter -match 'Wi-Fi|Wireless|WLAN' } | Select-Object -First 1
if (-not $best) {
    $best = $adapters | Where-Object { $_.Adapter -match 'Ethernet|LAN' } | Select-Object -First 1
}
if (-not $best) {
    $best = $adapters | Select-Object -First 1
}

if ($best) {
    $url = "http://$($best.IP):8000"
    Write-Host "  URL para la APK:  " -NoNewline
    Write-Host $url -ForegroundColor Green
    Write-Host ""
    Write-Host "  Copia esta URL en Settings > Servidor API" -ForegroundColor DarkGray
} else {
    Write-Host "  No se encontraron interfaces de red activas" -ForegroundColor Red
}

Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""
