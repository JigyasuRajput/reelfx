# reelfx installer for Windows. One command, in PowerShell:
#   irm https://raw.githubusercontent.com/igennova/reelfx/main/install.ps1 | iex
# It clones reelfx to ~\reelfx (or $env:REELFX_HOME), installs Git / Python / Node / FFmpeg with winget if they're missing,
# downloads whisper.cpp, makes a Python venv, puts `reelfx` on your PATH, links the agent skills, and downloads a Whisper model.
$ErrorActionPreference = 'Continue'   # native tools write progress to stderr; real failures are checked explicitly
$ProgressPreference = 'SilentlyContinue'

function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Has($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function Need($cmd, $id, $what) {
  if (Has $cmd) { return }
  if (-not (Has 'winget')) { throw "reelfx needs $what. Install it (winget install $id), then run this again." }
  Write-Host "installing $what"
  winget install --id $id -e --accept-source-agreements --accept-package-agreements --silent | Out-Null
  Refresh-Path
  if (-not (Has $cmd)) { throw "$what was installed but isn't on PATH yet. Open a new PowerShell window and run this again." }
}
function Add-UserPath($dir) {
  $p = [Environment]::GetEnvironmentVariable('Path', 'User')
  if (-not (($p -split ';') -contains $dir)) { [Environment]::SetEnvironmentVariable('Path', ($(if ($p) { "$p;" } else { '' }) + $dir), 'User') }
  if (-not (($env:Path -split ';') -contains $dir)) { $env:Path = "$env:Path;$dir" }
}

# Run through `irm | iex`: there's no repo next to this script yet, so clone it and run the real installer from there.
$D = $PSScriptRoot
if (-not $D -or -not (Test-Path (Join-Path $D 'bin\reelfx.cmd'))) {
  Need 'git' 'Git.Git' 'Git'
  $R = if ($env:REELFX_HOME) { $env:REELFX_HOME } else { Join-Path $HOME 'reelfx' }
  if (Test-Path (Join-Path $R '.git')) { Write-Host "updating $R"; git -C $R pull --ff-only -q }
  else { Write-Host "downloading reelfx -> $R"; git clone -q --depth 1 https://github.com/igennova/reelfx.git $R }
  if (-not (Test-Path (Join-Path $R 'install.ps1'))) { throw "Could not download reelfx into $R." }
  & (Join-Path $R 'install.ps1'); return
}

# System tools.
Need 'node' 'OpenJS.NodeJS.LTS' 'Node.js'
Need 'ffmpeg' 'Gyan.FFmpeg' 'FFmpeg'
# a Python 3.10+: the py launcher first (python.exe may be the Microsoft Store stub)
$py = $null
foreach ($c in @(@('py', '-3.12'), @('py', '-3.13'), @('py', '-3.11'), @('py', '-3'), @('python'))) {
  if (-not (Has $c[0])) { continue }
  $v = & $c[0] @($c | Select-Object -Skip 1) -c 'import sys; print(sys.version_info >= (3, 10))' 2>$null
  if ("$v".Trim() -eq 'True') { $py = $c; break }
}
if (-not $py) { Need 'python' 'Python.Python.3.12' 'Python 3.12'; $py = @('python') }

# whisper.cpp (speech to text): the official Windows build from GitHub, into ~\.reelfx\whisper
$W = Join-Path $HOME '.reelfx\whisper'
$wc = Get-ChildItem $W -Recurse -Filter 'whisper-cli.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not (Has 'whisper-cli') -and -not $wc) {
  Write-Host 'downloading whisper.cpp'
  $h = @{ 'User-Agent' = 'reelfx-installer' }
  if ($env:GITHUB_TOKEN) { $h['Authorization'] = "Bearer $env:GITHUB_TOKEN" }
  $rel = Invoke-RestMethod 'https://api.github.com/repos/ggml-org/whisper.cpp/releases/latest' -Headers $h -ErrorAction Stop
  $asset = $rel.assets | Where-Object { $_.name -eq 'whisper-bin-x64.zip' } | Select-Object -First 1
  if (-not $asset) { throw 'Could not find the whisper.cpp Windows download. Get whisper-bin-x64.zip from github.com/ggml-org/whisper.cpp/releases and unzip it into ~\.reelfx\whisper.' }
  New-Item -ItemType Directory -Force $W | Out-Null
  $zip = Join-Path $env:TEMP 'whisper-bin-x64.zip'
  Invoke-WebRequest $asset.browser_download_url -OutFile $zip -ErrorAction Stop
  Expand-Archive $zip -DestinationPath $W -Force -ErrorAction Stop
  Remove-Item $zip
  $wc = Get-ChildItem $W -Recurse -Filter 'whisper-cli.exe' | Select-Object -First 1
  if (-not $wc) { throw 'whisper.cpp downloaded, but whisper-cli.exe is not in it.' }
}
if ($wc) { Add-UserPath $wc.DirectoryName }

# Python venv with numpy (+ the Claude SDK and MCP for the AI features)
$venv = Join-Path $D '.venv'
if (Test-Path $venv) { Remove-Item -Recurse -Force $venv }
& $py[0] @($py | Select-Object -Skip 1) -m venv $venv
$vpy = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $vpy)) { throw "Could not create a Python venv in $venv." }
& $vpy -m pip install -q --upgrade pip 2>$null | Out-Null
& $vpy -m pip install -q numpy anthropic mcp
if ($LASTEXITCODE -ne 0) { throw 'pip could not install numpy. Check your internet connection and run this again.' }
Write-Host "python: $(& $vpy --version) -> $venv"

# `reelfx` on PATH: a small launcher in ~\.reelfx\bin
$B = Join-Path $HOME '.reelfx\bin'
New-Item -ItemType Directory -Force $B | Out-Null
Set-Content -Encoding ascii (Join-Path $B 'reelfx.cmd') "@echo off`r`ncall `"$D\bin\reelfx.cmd`" %*"
Add-UserPath $B

# Agent skills for Claude Code (~\.claude\skills), as directory junctions (no admin needed)
$S = Join-Path $HOME '.claude\skills'
New-Item -ItemType Directory -Force $S | Out-Null
Get-ChildItem (Join-Path $D 'skills') -Directory | ForEach-Object {
  $link = Join-Path $S $_.Name
  if (Test-Path $link) { (Get-Item $link).Delete() }
  New-Item -ItemType Junction -Path $link -Target $_.FullName | Out-Null
}

# Checks everything and downloads a Whisper model (~1.6 GB, once) if none is found.
& (Join-Path $D 'bin\reelfx.cmd') doctor --fix
Write-Host ''
Write-Host 'reelfx is installed. Open a new terminal and start the editor with:  reelfx app'
