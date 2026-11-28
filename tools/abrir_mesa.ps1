# Abre a mesa de montagem (interface nova) com acesso pelo telemovel.
# Fechar a janela para o programa.
$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$port = 8765
$host.UI.RawUI.WindowTitle = 'Puzzle - mesa de montagem (fecha esta janela para parar)'

function Test-Porta { try { Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$port/novo/" -TimeoutSec 2 | Out-Null; $true } catch { $false } }

$ip = try { (Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } | Select-Object -First 1).IPv4Address.IPAddress } catch { $null }
$pc = "http://127.0.0.1:$port/novo/"
$tel = if ($ip) { "http://${ip}:$port/novo/" } else { '(sem rede: liga o PC ao Wi-Fi)' }

Write-Host ''
Write-Host '  Mesa de montagem' -ForegroundColor Cyan
Write-Host "  No PC:        $pc"
Write-Host "  No telemóvel: $tel" -ForegroundColor Green
Write-Host '  (o telemóvel tem de estar no mesmo Wi-Fi)'
Write-Host ''
Write-Host '  Para parar: fecha esta janela.' -ForegroundColor Yellow
Write-Host ''

if (Test-Porta) {
	Write-Host '  O programa já estava aberto: só abro o browser.'
	Start-Process $pc
	Start-Sleep 4
	exit 0
}

# abre o browser quando o servidor responder (até 5 min)
Start-Job -ArgumentList $pc -ScriptBlock {
	param($url)
	for ($i = 0; $i -lt 300; $i++) {
		try { Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 2 | Out-Null; Start-Process $url; break } catch { Start-Sleep 1 }
	}
} | Out-Null

& "$repo\.venv\Scripts\python.exe" -m src.server --project projects\alpes --ui novo --lan
Write-Host ''
Write-Host '  O programa parou. Podes fechar esta janela.'
Read-Host | Out-Null
