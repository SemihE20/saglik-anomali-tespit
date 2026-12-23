[CmdletBinding()]
param(
    [string]$Sunucu = 'tcp:127.0.0.1,1433',
    [string]$IkinciKopya = $env:VTYS_BACKUP_SECONDARY,
    [ValidateRange(7, 3650)][int]$SaklamaGunu = 30,
    [ValidateRange(1, 1024)][int]$DiskUyariGB = 5,
    [switch]$GeriYuklemeyiDene
)

$ErrorActionPreference = 'Stop'
$sqlcmd = (Get-Command sqlcmd.exe -ErrorAction Stop).Source
$logDirectory = Join-Path $env:LOCALAPPDATA 'VTYS\Yedekleme'
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
$logPath = Join-Path $logDirectory 'yedekleme.log'
$backupDirectory = Join-Path $env:ProgramData 'VTYS\SqlYedekleri'
$managedName = '^SaglikPlatformu_\d{8}_[a-fA-F0-9]{32}\.bak$'
$warning = $false

function Write-BackupWarning([string]$Message) {
    Write-Warning $Message
    Add-Content -LiteralPath $logPath -Encoding UTF8 -Value "[$(Get-Date -Format o)] UYARI: $Message"
}

function Remove-ExpiredBackups([string]$Directory) {
    $cutoff = [datetime]::UtcNow.AddDays(-$SaklamaGunu)
    $files = Get-ChildItem -LiteralPath $Directory -File -Filter 'SaglikPlatformu_*.bak' |
        Where-Object { $_.Name -match $managedName -and -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } |
        Sort-Object LastWriteTimeUtc -Descending
    foreach ($file in ($files | Select-Object -Skip 7 | Where-Object LastWriteTimeUtc -lt $cutoff)) {
        Remove-Item -LiteralPath $file.FullName -ErrorAction Stop
        Add-Content -LiteralPath $logPath -Encoding UTF8 -Value "Suresi dolan yedek silindi: $($file.FullName)"
    }
}

if (-not (Test-Path -LiteralPath $backupDirectory -PathType Container)) {
    throw "SQL Server yedek klasoru hazirlanmamis: $backupDirectory"
}
if ($backupDirectory.Contains("'") -or $backupDirectory.Contains('$(')) { throw 'Desteklenmeyen yedek klasoru adi.' }
$backupDrive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($backupDirectory))
if ($backupDrive.AvailableFreeSpace -lt $DiskUyariGB * 1GB) {
    Write-BackupWarning "Yedek diski bos alani $DiskUyariGB GB altinda."
    $warning = $true
}
$restoreTest = [int]$GeriYuklemeyiDene.IsPresent
$env:VTYS_BACKUP_DIR = $backupDirectory
Add-Content -LiteralPath $logPath -Encoding UTF8 -Value "[$(Get-Date -Format o)] Yedekleme basladi"
$ErrorActionPreference = 'Continue'
try {
    $output = & $sqlcmd -S $Sunucu -E -C -b -r 0 -l 15 `
        -i (Join-Path $PSScriptRoot 'sql\05_yedekleme.sql') -v "VTYS_RESTORE_TEST=$restoreTest" 2>&1
    $result = $LASTEXITCODE
} finally {
    $ErrorActionPreference = 'Stop'
}
$output | Add-Content -LiteralPath $logPath -Encoding UTF8
$output | Write-Output
if ($result -eq 0) {
    $created = @($output | Where-Object { $_ -is [string] -and $_.StartsWith($backupDirectory + '\', [StringComparison]::OrdinalIgnoreCase) -and (Split-Path $_ -Leaf) -match $managedName })
    if ($created.Count -ne 1 -or -not (Test-Path -LiteralPath $created[0] -PathType Leaf)) { throw 'Yeni yedek dosyasi dogrulanamadi.' }
    if ($IkinciKopya) {
        try {
            $destination = (Resolve-Path -LiteralPath $IkinciKopya).ProviderPath
            if ([IO.Path]::GetPathRoot($destination) -eq [IO.Path]::GetPathRoot($backupDirectory)) {
                throw 'Ikinci kopya farkli bir disk veya ag paylasiminda olmali.'
            }
            $name = Split-Path $created[0] -Leaf
            $pending = Join-Path $destination ($name + '.partial')
            Copy-Item -LiteralPath $created[0] -Destination $pending -ErrorAction Stop
            if ((Get-FileHash -LiteralPath $created[0]).Hash -ne (Get-FileHash -LiteralPath $pending).Hash) { throw 'Kopya saglama toplami uyusmadi.' }
            Rename-Item -LiteralPath $pending -NewName $name -ErrorAction Stop
            Remove-ExpiredBackups $destination
        } catch {
            Write-BackupWarning "Ikinci kopya tamamlanamadi. Yerel yedek olusturuldu. $($_.Exception.Message)"
            $result = 2
        }
    }
    Remove-ExpiredBackups $backupDirectory
    if ($result -eq 0 -and $warning) { $result = 2 }
}
Add-Content -LiteralPath $logPath -Encoding UTF8 -Value "[$(Get-Date -Format o)] Cikis kodu: $result"
exit $result
