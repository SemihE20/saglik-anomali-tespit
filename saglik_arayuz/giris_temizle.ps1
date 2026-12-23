$ErrorActionPreference = 'Stop'
$sqlcmd = (Get-Command sqlcmd.exe -ErrorAction Stop).Source
$folder = Join-Path $env:LOCALAPPDATA 'VTYS\GirisBakimi'
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$log = Join-Path $folder 'temizlik.log'
$ErrorActionPreference = 'Continue'
$output = & $sqlcmd -S 'tcp:127.0.0.1,1433' -E -C -b -l 15 -d SaglikPlatformu -Q 'EXEC dbo.EskiGirisDenemeleriniTemizle;' 2>&1
$result = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
Add-Content -LiteralPath $log -Encoding UTF8 -Value "[$(Get-Date -Format o)]"
$output | Add-Content -LiteralPath $log -Encoding UTF8
Add-Content -LiteralPath $log -Encoding UTF8 -Value "Cikis kodu: $result"
exit $result
