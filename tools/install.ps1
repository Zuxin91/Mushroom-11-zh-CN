[CmdletBinding()]
param(
    [string]$GameDirectory
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot

function Get-DefaultGameDirectory {
    param([string]$Root)
    if (Test-Path -LiteralPath (Join-Path $Root 'Mushroom_11.exe')) { return $Root }
    $candidates = @(
        'C:\Program Files (x86)\Steam\steamapps\common\Mushroom 11',
        'C:\Program Files\Steam\steamapps\common\Mushroom 11'
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath (Join-Path $candidate 'Mushroom_11.exe')) { return $candidate }
    }
    return $null
}

try {
    if (-not $GameDirectory) { $GameDirectory = Get-DefaultGameDirectory -Root $ProjectRoot }
    if (-not $GameDirectory) {
        throw 'Cannot find Mushroom 11. Pass -GameDirectory "C:\path\to\Mushroom 11".'
    }
    if (-not (Test-Path -LiteralPath $GameDirectory)) {
        throw "Game directory does not exist: $GameDirectory"
    }
    $GameDirectory = (Resolve-Path -LiteralPath $GameDirectory).Path
    if (-not (Test-Path -LiteralPath (Join-Path $GameDirectory 'Mushroom_11.exe'))) {
        throw "Mushroom_11.exe was not found in $GameDirectory. Please pass the Mushroom 11 installation folder."
    }
    if (Get-Process -Name 'Mushroom_11' -ErrorAction SilentlyContinue) {
        throw 'Mushroom 11 is running. Please exit the game completely, then run the installer again.'
    }

    $payloadRoot = Join-Path $ProjectRoot '直接复制到游戏目录'
    $manifestPath = Join-Path $ProjectRoot 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath) -or -not (Test-Path -LiteralPath $payloadRoot)) {
        throw '直接复制到游戏目录/ or manifest.json is missing. Extract the complete release ZIP.'
    }
    $manifest = Get-Content -LiteralPath $manifestPath -Encoding UTF8 -Raw | ConvertFrom-Json
    $stateRoot = Join-Path $GameDirectory '.m11-zh'
    $backupRoot = Join-Path $stateRoot 'backup'

    Write-Host ''
    Write-Host "Mushroom 11 Simplified Chinese localization $($manifest.version)" -ForegroundColor Cyan
    Write-Host "Game directory: $GameDirectory"
    Write-Host ''

    foreach ($entry in $manifest.files) {
        $relative = [string]$entry.path
        if ([System.IO.Path]::IsPathRooted($relative) -or $relative -match '(^|[\\/])\.\.([\\/]|$)') {
            throw "Unsafe path in manifest: $relative"
        }
        $source = Join-Path $payloadRoot $relative
        if (-not (Test-Path -LiteralPath $source)) { throw "Patch file missing: $relative" }
        $expectedHash = ([string]$entry.sha256).ToLowerInvariant()
        $actualHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualHash -ne $expectedHash) {
            throw "Patch checksum mismatch: $relative"
        }

        $destination = Join-Path $GameDirectory $relative
        $destinationDir = Split-Path -Parent $destination
        if (-not (Test-Path -LiteralPath $destinationDir)) { New-Item -ItemType Directory -Path $destinationDir -Force | Out-Null }

        $backup = Join-Path $backupRoot $relative
        if (-not (Test-Path -LiteralPath $backup)) {
            if (-not (Test-Path -LiteralPath $destination)) {
                throw "A required original game file is missing: $relative. Repair the game in Steam first."
            }
            $destinationHash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($destinationHash -eq $expectedHash) {
                throw "The game already contains this patch but no original backup exists: $relative. Use Steam 'Verify integrity of game files' first."
            }
            $backupDir = Split-Path -Parent $backup
            if (-not (Test-Path -LiteralPath $backupDir)) { New-Item -ItemType Directory -Path $backupDir -Force | Out-Null }
            Copy-Item -LiteralPath $destination -Destination $backup -Force
            Write-Host "  backed up  $relative"
        } else {
            Write-Host "  backup kept $relative"
        }

        if (Test-Path -LiteralPath $destination) {
            $item = Get-Item -LiteralPath $destination -Force
            if ($item.IsReadOnly) { $item.IsReadOnly = $false }
        }
        Copy-Item -LiteralPath $source -Destination $destination -Force
        Write-Host "  installed  $relative"
    }

    if (-not (Test-Path -LiteralPath $stateRoot)) { New-Item -ItemType Directory -Path $stateRoot -Force | Out-Null }
    $state = [ordered]@{
        name = 'Mushroom 11 Simplified Chinese Localization'
        version = $manifest.version
        installed_at = (Get-Date).ToString('o')
        game_directory = $GameDirectory
    }
    $state | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stateRoot 'install.json') -Encoding UTF8

    Write-Host ''
    Write-Host 'Installation complete.' -ForegroundColor Green
    Write-Host 'To restore the original files, run:'
    Write-Host "  powershell -ExecutionPolicy Bypass -File `"$(Join-Path $ProjectRoot 'tools\uninstall.ps1')`" -GameDirectory `"$GameDirectory`""
    Write-Host 'Original files are kept in .m11-zh\backup inside the game folder.'
    exit 0
}
catch {
    Write-Host ''
    Write-Host ('Installation failed: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host 'No original backup is overwritten by this installer. If the game folder is protected, run PowerShell as administrator.'
    exit 1
}
