# Running the workflow on Windows

Status 2026-11-26 (release 0.2.0): **not yet tested on a real Windows machine.** Everything below is written for
Windows 10/11 and was checked on macOS (for real or simulated); a Windows machine needs to run every item under
"Needs a Windows machine" before handing this to Windows users.

## How it works

- **Claude Desktop -> Code tab** runs commands with **Git Bash** when Git for Windows is installed (PowerShell
  otherwise). Git for Windows is required => the commands in SKILL.md (`cd … && …`, `$VAR`, `/` paths) run exactly as
  on a Mac. Doctor reports MISSING when it does not find `git` + `bash.exe`.
- **Python**: skills call `python3 -I <script>`. On Windows the `python3` command exists when Python is installed with
  the **Python install manager** (`winget install -e --id 9NQ7512CXL7T`, then `py install 3.12`). The Microsoft Store
  `python3` alias (opens the Store, exit 9009) does not count — doctor really runs it. venv: `.venv\Scripts\python.exe`
  (Mac: `.venv/bin/python`); the scripts find the right path per system.
- **UTF-8**: scripts read/write json and md files with non-ASCII text using Python's default encoding. The Windows
  default is cp1252 => errors or garbled text. Doctor checks `python3`; you need one of: Python ≥ 3.15 (UTF-8 by
  default, PEP 686) or «Beta: Use Unicode UTF-8 for worldwide language support» turned on (Settings -> Time & language
  -> Language & region -> Administrative language settings -> Change system locale), then a restart. `-I` makes Python
  ignore the `PYTHONUTF8` variable, so setting the variable is not enough.
- **cremi**: npm installs `cremi.cmd`; the scripts do not go through `cmd.exe` (cmd misreads `% ^ & "` in prompts) but
  call `node …\@cremi_ai\cli\dist\index.js` directly (`scripts/_cremi_argv.py`). Where the token is stored:
  `cremi doctor`, `cremi login --help`.
- **Credit-cap hook** is declared for both the Bash and the PowerShell tool (`.claude/settings.json`). The hook path is
  built in Python from the `CLAUDE_PROJECT_DIR` environment variable (no shell variable syntax, because `${…}` in
  PowerShell is a PowerShell variable), and `; exit $LASTEXITCODE` lets exit 2 (block) through in both bash and
  PowerShell. It recognises `cremi.cmd`, `cremi.ps1`, `C:\…\cremi.cmd`.
- No `node` + package JS found next to `cremi.cmd` (e.g. installed with pnpm) => the scripts refuse to run a cremi
  command with `" % & | ^ < > !` in its arguments instead of letting cmd.exe break the prompt; reinstall with
  `npm install -g @cremi_ai/cli@latest`.
- Login: `doctor.py --login` calls `cremi login` (≥0.8) through `node index.js`; the CLI opens the browser with
  `cmd /c start`. The token never goes through the clipboard.
- Installing cremi on Windows: `npm install -g @cremi_ai/cli@0.8` (no `^`: cmd.exe swallows it). Do not use
  `cremi.ai/install.sh` (an `sh` script, not tested under Git Bash; the Windows npm prefix has no `bin/`).
- Not tested: when `node` + package JS are not found and the call has to go through `cremi.cmd`, the 630 s guard of
  `--login` (`p.kill`) only kills `cmd.exe`; the child `node` process may keep running until the code expires.
- **ffmpeg**: file paths inside a filtergraph (`lut3d=file=…`) are converted to `/` and `C\:` (`apply-look.py`,
  `assemble-mv.py`).

## bash <-> PowerShell (when Claude has to use the PowerShell tool)

| bash / Git Bash | PowerShell |
|---|---|
| `a && b` | `a; if ($?) { b }` (PowerShell 7 has `&&`; Windows PowerShell 5.1 does not) |
| `export NAME=value` | `$env:NAME = "value"` |
| `"$(command)"` | `(command)` |
| strings with `$`, `` ` `` | wrap in single quotes `'…'` (inside double quotes PowerShell substitutes `$x`, `` ` `` is the escape character) |
| `.venv/bin/python` | `.venv\Scripts\python.exe` |
| `kill "$(cat x.pid)"` | `Stop-Process -Id (Get-Content x.pid)` |

`ffmpeg`, `cremi`, `python3 -I <script>` are typed the same in both shells. An ffmpeg filtergraph with `'` and `:` is
passed through a Python script (argv list) rather than typed by hand in PowerShell.

## Tested (on a Mac, 2026-11-25 to 2026-11-26)

- A real `python3 scripts/doctor.py`: check, `--install`, `--required-only`, reading the `.venv` packages from
  `requirements.txt`, `--login` (CLI 0.7.0 built from source + a fake device-flow server on localhost: link + code show
  up at once, token written with mode 600; a site without the login page => reports "the Cremi site does not accept
  browser login yet"). The thin `scripts/doctor.sh` wrapper.
- `scripts/doctor.ps1` with a downloaded PowerShell 7.7 (osx-arm64): parser 0 errors, calls `doctor.py` with the right
  flags and exit code, the "no python ≥ 3.10" branch prints the instructions. Windows PowerShell 5.1 not run.
- `apply-look.py` against the old `apply-look.sh`: 4 looks + `ss/t` trimming give identical frames (md5 of decoded
  frames), regenerated LUTs identical. `assemble-mv.py export --lut` with a path containing `:` and spaces works.
- `_cremi_argv.py` Windows branch by simulation (`os.name = "nt"`, `cremi.cmd` + a fake package) =>
  `[node, …\index.js, …]`.
- Hook: the command line in `settings.json` run under `sh`, `bash`, `pwsh` => exit 2 for `cremi image` and
  `C:\npm\cremi.cmd video`, 0 for `ls`. Doctor under the system python 3.9 (reports python MISSING, does not build
  `.venv` with 3.9).
- `python3 -m unittest discover -s tests` (including the `cremi.cmd`, `& cremi.ps1`, `.\cremi.cmd`, `C:\…\cremi.cmd`,
  `Set-Location …; cremi video` cases).
- grep for `/bin/`, `~/`, `$HOME`, `source `, `&&`, `export ` in SKILL.md files and scripts: what is left is only
  shebangs, the `.sh` wrappers, `os.path.expanduser("~/…")` (Windows reads `~` as `%USERPROFILE%`), and
  `cd … && …` commands (run in Git Bash; PowerShell equivalents in the table above).

## Needs a Windows machine (not tested)

1. Clean machine: Claude Desktop + Git for Windows, open the repo, say "set it up for me" => `doctor.ps1` (no python
   yet) installs the Python install manager; is `python3` really available in Git Bash and in PowerShell; does the
   Store alias get in the way.
2. `python3 scripts/doctor.py --install --yes`: the winget ids are right and install (`OpenJS.NodeJS.LTS`,
   `Gyan.FFmpeg`, `Git.Git`, `ImageMagick.ImageMagick`, `yt-dlp.yt-dlp`, `GitHub.cli`); does the PATH re-read from the
   registry see the new commands in the same session; UAC prompts; Chocolatey when winget is missing.
3. UTF-8: run `project.py create` + `analyze-song.py` with a non-ASCII song title on a machine without UTF-8 turned on
   => does doctor report it, and are the errors gone once it is turned on.
4. `torch`/`torchaudio`/`beat_this` install on Windows with Python 3.12 (beat_this installs from git => needs Git);
   HDemucs time on CPU; models downloaded to `%USERPROFILE%\.cache\torch\hub`.
5. The whisper-cli zip build of whisper.cpp works with `vocals_and_lyrics.py` (command name `whisper-cli.exe`).
6. `cremi` through `node index.js`: `python3 scripts/check-model-table.py`, and
   `cremi-spend.py … -- cremi video "<prompt with % & ^ \">" … --quote` (0 credits) keeps the prompt intact.
7. `doctor.py --login`: `cremi login` opens the default browser (`cmd /c start`), the link + code show up in the Code
   tab output, `cremi doctor` reports Connected after clicking Allow.
8. Hook in Claude Desktop on Windows: `cremi image …` is blocked in the Bash tool and the PowerShell tool (with and
   without Git Bash); the hook does not break normal commands; the `Bash|PowerShell` matcher matches the tool names.
9. ffmpeg: `apply-look.py` and `assemble-mv.py export --lut C:\…\x.cube` on a real `C:` drive.
10. `python3 -m unittest discover -s tests` (with the tests' `cremi.cmd` shim).

Record the result of each item in the table in `docs/known-issues.md` (#12) once tested.
