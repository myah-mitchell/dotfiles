<#
.SYNOPSIS
    Windows-side setup for dotfiles: installs JetBrainsMono Nerd Font (NF/NFM/NFP).
    Called on WSL2 by dfutil through scripts/windows-setup.sh.
#>
$ErrorActionPreference = 'Continue'
$ProgressPreference    = 'SilentlyContinue'

function log  { param([string]$m) Write-Host '[dotfiles]' -ForegroundColor Cyan   -NoNewline; Write-Host " $m" }
function ok   { param([string]$m) Write-Host '[+]'        -ForegroundColor Green  -NoNewline; Write-Host " $m" }

# --- JetBrainsMono Nerd Font (NF / NFM / NFP, no NL variants) ----------
log 'Checking JetBrainsMono Nerd Font...'
$fontDir = "$env:LOCALAPPDATA\Microsoft\Windows\Fonts"
# Check by file presence; NF files start with JetBrainsMonoNerdFont (not JetBrainsMonoNL)
$existing = Get-ChildItem $fontDir -Filter 'JetBrainsMonoNerdFont*.ttf' -ErrorAction SilentlyContinue
if ($existing) {
    ok "JetBrainsMono Nerd Font already installed ($($existing.Count) files)"
} else {
    log 'Downloading JetBrainsMono Nerd Font (~200 MB)...'
    $zipPath     = "$env:TEMP\JetBrainsMono.zip"
    $extractPath = "$env:TEMP\JetBrainsMonoNF"
    Invoke-WebRequest 'https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.zip' -OutFile $zipPath
    log 'Extracting and installing font files...'
    Expand-Archive $zipPath -DestinationPath $extractPath -Force
    $regPath = 'HKCU:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
    New-Item -ItemType Directory -Force $fontDir | Out-Null
    $count = 0
    # Install NF, NFM, NFP; JetBrainsMonoNerdFont* naturally excludes NL variants
    Get-ChildItem $extractPath -Filter 'JetBrainsMonoNerdFont*.ttf' | ForEach-Object {
        $dest = "$fontDir\$($_.Name)"
        Copy-Item $_.FullName $dest -Force
        New-ItemProperty -Path $regPath -Name "$($_.BaseName) (TrueType)" -Value $dest -Force | Out-Null
        $count++
    }
    ok "JetBrainsMono Nerd Font installed ($count files)"
}
