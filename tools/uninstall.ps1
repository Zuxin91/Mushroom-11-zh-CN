[CmdletBinding()]
param(
    [string]$GameDirectory
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot

$OriginalHashes = @{
    'Mushroom_11_Data/resources.assets' = '1e14d18eb0c042e1ebd103abe3a81b58aab7e038cdb474b41580a756806e36f0'
    'Mushroom_11_Data/sharedassets0.assets' = 'e884acd484f3284611434b62e5e9c40b74a9f1cc312b1bcea0d9a38f5b9cf78e'
    'Mushroom_11_Data/sharedassets2.assets' = '35445fa150921656f3179ce33b0048841d41cd361f48abee91ab07b70c4becce'
    'Mushroom_11_Data/Managed/Assembly-CSharp.dll' = '8976bdea22cb5e2cdb9f44b8c606e7d64aad44fd04deb906668e8a09abfe031d'
}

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
    if (Get-Process -Name 'Mushroom_11' -ErrorAction SilentlyContinue) {
        throw 'Mushroom 11 is running. Please exit the game completely, then run the uninstaller again.'
    }
    $manifestPath = Join-Path $ProjectRoot 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw 'manifest.json is missing. Run this script from the release ZIP or the project folder.'
    }
    $manifest = Get-Content -LiteralPath $manifestPath -Encoding UTF8 -Raw | ConvertFrom-Json
    $backupRoot = Join-Path $GameDirectory '.m11-zh\backup'
    if (-not (Test-Path -LiteralPath $backupRoot)) {
        throw 'No localization backup was found. Use Steam "Verify integrity of game files" to restore the English files.'
    }

    Write-Host ''
    Write-Host 'Restoring original Mushroom 11 files...'
    foreach ($entry in $manifest.files) {
        $relative = [string]$entry.path
        $backup = Join-Path $backupRoot $relative
        $destination = Join-Path $GameDirectory $relative
        if (-not (Test-Path -LiteralPath $backup)) {
            Write-Warning "Original backup missing, skipped: $relative"
            continue
        }
        if (Test-Path -LiteralPath $destination) {
            $item = Get-Item -LiteralPath $destination -Force
            if ($item.IsReadOnly) { $item.IsReadOnly = $false }
        }
        Copy-Item -LiteralPath $backup -Destination $destination -Force
        $expected = $OriginalHashes[$relative.Replace('\', '/')]
        if ($expected) {
            $actual = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($actual -ne $expected) {
                Write-Warning "Restored file hash differs from the expected original: $relative"
            }
        }
        Write-Host "  restored   $relative"
    }
    Write-Host ''
    Write-Host 'Restore complete. The backup folder .m11-zh was kept for safety.' -ForegroundColor Green
    exit 0
}
catch {
    Write-Host ''
    Write-Host ('Restore failed: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host 'You can also use Steam: Library -> Mushroom 11 -> Properties -> Installed Files -> Verify integrity of game files.'
    exit 1
}
