# Thin wrapper for Windows PowerShell: all the work is in scripts/doctor.py, same flags.
#   powershell -ExecutionPolicy Bypass -File scripts\doctor.ps1 [--install [--yes] [--required-only]] [--login [--no-browser]]
# This file uses ASCII ONLY: Windows PowerShell 5.1 reads a .ps1 without BOM in the ANSI code page.
# No Python yet: prints how to install it; with --install --yes it installs the Python install manager via winget
# (it provides python3). The old flags --cai --dong-y work too.
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = '1'
$doctor = Join-Path $PSScriptRoot 'doctor.py'
$check = 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'

function Test-Py([string[]]$cmd) {
    $exe = $cmd[0]
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { return $false }
    $rest = @()
    if ($cmd.Length -gt 1) { $rest = $cmd[1..($cmd.Length - 1)] }
    try { & $exe @rest -c $check 2>$null | Out-Null } catch { return $false }
    return ($LASTEXITCODE -eq 0)   # the Microsoft Store python3 alias returns 9009 => skip it
}

foreach ($cand in @(@('python3'), @('py', '-3'), @('python'))) {
    if (Test-Py $cand) {
        $exe = $cand[0]
        $rest = @()
        if ($cand.Length -gt 1) { $rest = $cand[1..($cand.Length - 1)] }
        & $exe @rest -X utf8 $doctor @args
        exit $LASTEXITCODE
    }
}

Write-Output 'MISSING python >= 3.10 (the skills need the python3 command).'
Write-Output '  Install: winget install -e --id 9NQ7512CXL7T   (Python install manager, provides python3)'
Write-Output '  then:    py install 3.12'
Write-Output '  If python3 opens the Microsoft Store: Settings > Apps > Advanced app settings > App execution aliases > turn off python3.exe / python.exe of "App Installer".'
$install = ($args -contains '--install') -or ($args -contains '--cai')
$yes = ($args -contains '--yes') -or ($args -contains '--dong-y')
if ($install -and $yes) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Output 'No winget: install "App Installer" from the Microsoft Store, or download Python from https://www.python.org/downloads/windows/'
        exit 1
    }
    winget install -e --id 9NQ7512CXL7T --accept-source-agreements --accept-package-agreements
    if (Get-Command py -ErrorAction SilentlyContinue) { py install 3.12 }
    Write-Output 'Python install step done: quit Claude Desktop completely, reopen it, then run doctor again.'
}
exit 1
