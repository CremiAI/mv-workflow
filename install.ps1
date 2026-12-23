# One-line install of the Cremi MV workflow on Windows (PowerShell):
#
#   irm https://raw.githubusercontent.com/CremiAI/mv-workflow/main/install.ps1 | iex
#
# It installs Git if missing (winget), downloads the repo, installs what is missing (Python, Node + Cremi CLI, ffmpeg,
# the Python .venv and the song-analysis models) with scripts\doctor.ps1, signs you in to Cremi in the browser (you
# click Allow) and prints the first thing to say to Claude Code or Codex. Run it again at any time.
# Options (environment variables): CREMI_MV_DIR (default ~\cremi-mv-workflow) . CREMI_MV_MINIMAL=1 (skip the ~5 GB
# song-analysis packages) . CREMI_MV_NO_LOGIN=1 . CREMI_MV_REPO (git URL or local path to clone from).
# Nothing here costs credits, writes to ~\.claude or ~\.codex, or runs `cremi mcp install` / `cremi skill install`.
# ASCII only: Windows PowerShell 5.1 reads a .ps1 without BOM in the ANSI code page.

& {
    $ErrorActionPreference = 'Continue'
    $repo = if ($env:CREMI_MV_REPO) { $env:CREMI_MV_REPO } else { 'https://github.com/CremiAI/mv-workflow' }
    $dir = if ($env:CREMI_MV_DIR) { $env:CREMI_MV_DIR } else { Join-Path $HOME 'cremi-mv-workflow' }
    $extra = @()
    if ($env:CREMI_MV_MINIMAL -eq '1') { $extra += '--minimal' }
    $started = Get-Date
    function Step([string]$text) { Write-Output ''; Write-Output "== $text" }
    function Refresh-Path {
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
    }

    Step '1/4 Tools the installer needs (git)'
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            Write-Output 'Error: git is missing and winget is not available: install Git from https://git-scm.com/download/win, then run this again.'
            return
        }
        winget install -e --id Git.Git --accept-source-agreements --accept-package-agreements --silent
        Refresh-Path
    }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Output 'Error: git was installed but this window does not see it yet: open a new PowerShell window and run the same line again.'
        return
    }
    Write-Output ("ok: " + (git --version))

    Step "2/4 The workflow repo -> $dir"
    if (Test-Path (Join-Path $dir '.git')) {
        git -C $dir pull --ff-only -q
        if ($LASTEXITCODE -eq 0) { Write-Output 'updated' } else { Write-Output 'kept as is (local changes; update later with: git pull)' }
    } elseif ((Test-Path $dir) -and (Get-ChildItem -Force $dir | Select-Object -First 1)) {
        Write-Output "Error: $dir exists and is not a clone of the workflow: move it away, or set CREMI_MV_DIR to another folder."
        return
    } else {
        git clone -q --depth 1 $repo $dir
        if ($LASTEXITCODE -ne 0) { Write-Output "Error: could not download $repo"; return }
        Write-Output 'downloaded'
    }
    Set-Location $dir
    $doctor = Join-Path $dir 'scripts\doctor.ps1'

    Step '3/4 Install what is missing (Python, Node + Cremi CLI, ffmpeg, Python packages, song-analysis models)'
    Write-Output 'This takes a few minutes the first time. Windows may ask you to allow an installer (UAC). Nothing here costs Cremi credits.'
    & powershell -NoProfile -ExecutionPolicy Bypass -File $doctor --install --yes @extra | Tee-Object -Variable first
    Refresh-Path
    if (-not ("$first" -match 'all required items present')) {
        # e.g. Python was installed just now: a second pass builds the .venv and the rest with it.
        Step '3/4 again, with the tools installed above'
        & powershell -NoProfile -ExecutionPolicy Bypass -File $doctor --install --yes @extra
        Refresh-Path
    }

    if ($env:CREMI_MV_NO_LOGIN -ne '1' -and [Environment]::UserInteractive -and -not $env:CI) {
        Step '4/4 Sign in to Cremi (the browser opens: sign in, check the code, click Allow)'
        & powershell -NoProfile -ExecutionPolicy Bypass -File $doctor --login
    } else {
        Step "4/4 Sign in to Cremi: skipped. Later: cd `"$dir`"; python scripts\doctor.py --login"
    }

    Step 'Check'
    $last = (& powershell -NoProfile -ExecutionPolicy Bypass -File $doctor @extra | Select-Object -Last 1)
    $secs = [int]((Get-Date) - $started).TotalSeconds
    if ("$last" -match 'all required items present') { Write-Output "Result: ready . $secs s" }
    else { Write-Output "Result: not ready: run  scripts\doctor.ps1  in $dir to see what is missing . $secs s" }
    Write-Output ''
    Write-Output 'Next (a NEW PowerShell window, so it sees the new PATH):'
    Write-Output "  cd `"$dir`"; claude        # Claude Code (or a Code tab in Claude Desktop on that folder)"
    Write-Output "  cd `"$dir`"; codex         # Codex: trust the folder, then type /hooks and approve the money hook"
    Write-Output 'Then say:  Make an MV from this song: <path to your audio file>'
}
