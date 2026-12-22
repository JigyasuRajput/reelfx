# reelfx installer for Windows. One command, in PowerShell:
#   irm https://raw.githubusercontent.com/igennova/reelfx/main/install.ps1 | iex
# It clones reelfx to ~\reelfx (or $env:REELFX_DIR), installs Git / Python / Node / FFmpeg with winget if they're missing,
# downloads whisper.cpp, makes a Python venv, puts `reelfx` on your PATH, links the agent skills, and downloads a Whisper model.
$ErrorActionPreference = 'Continue'   # native tools write progress to stderr; real failures are checked explicitly
$ProgressPreference = 'SilentlyContinue'

function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Has($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function Need($cmd, $id, $what) {
  if (Has $cmd) { return }
  $said = Get-App $id $what
  if (-not (Has $cmd)) { throw "$what could not be installed. $(Reason $said) Run this again; if it says the same, install $what by hand first ($($Pages[$cmd]))." }
}
$Pages = @{ git = 'https://git-scm.com/download/win'; node = 'https://nodejs.org'; ffmpeg = 'https://www.gyan.dev/ffmpeg/builds'; python = 'https://www.python.org/downloads' }
# Installs one app with winget (tried twice: a dropped download is the usual failure) and returns what winget said.
function Get-App($id, $what) {
  if (-not (Has 'winget')) { throw "reelfx uses winget, Windows' own installer, to get $what, and this PC does not have it. Open the Microsoft Store, search 'App Installer', install or update it, then run this again." }
  Write-Host "installing $what (if Windows asks, press Yes)"
  foreach ($try in 1, 2) {
    $said = winget install --id $id -e --source winget --accept-source-agreements --accept-package-agreements --silent 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) { break }
  }
  Refresh-Path
  $said
}
function Reason($said) { $l = @("$said" -split '[\r\n]+' | Where-Object { $_ -match '[a-z]{4}' })[-1]; if ($l) { "Windows said: $($l.Trim())" } else { '' } }
function Add-UserPath($dir) {
  $p = [Environment]::GetEnvironmentVariable('Path', 'User')
  if (-not (($p -split ';') -contains $dir)) { [Environment]::SetEnvironmentVariable('Path', ($(if ($p) { "$p;" } else { '' }) + $dir), 'User') }
  if (-not (($env:Path -split ';') -contains $dir)) { $env:Path = "$env:Path;$dir" }
}

# Run through `irm | iex`: there's no repo next to this script yet, so clone it and run the real installer from there.
$D = $PSScriptRoot
if (-not $D -or -not (Test-Path (Join-Path $D 'bin\reelfx.cmd'))) {
  Need 'git' 'Git.Git' 'Git'
  $R = if ($env:REELFX_DIR) { $env:REELFX_DIR } else { Join-Path $HOME 'reelfx' }
  if (Test-Path (Join-Path $R '.git')) { Write-Host "updating $R"; git -C $R pull --ff-only -q }
  else { Write-Host "downloading reelfx -> $R"; git clone -q --depth 1 https://github.com/igennova/reelfx.git $R }
  if (-not (Test-Path (Join-Path $R 'install.ps1'))) { throw "Could not download reelfx into $R." }
  # Windows blocks .ps1 files by default ("running scripts is disabled on this system"), so allow them for this one run only.
  # It changes no setting on the PC.
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $R 'install.ps1')
  if ($LASTEXITCODE -ne 0) {
    throw "reelfx was not installed; the reason is printed above. If it says running scripts is disabled, this PC's administrator has locked that setting: ask them to allow scripts."
  }
  Refresh-Path; return
}

# System tools.
Need 'node' 'OpenJS.NodeJS.LTS' 'Node.js'
# HyperFrames needs Node 22+
$nv = [int]((node -p "process.versions.node.split('.')[0]") 2>$null)
if ($nv -lt 22) {
  if (-not (Has 'winget')) { throw "reelfx needs Node.js 22 or newer (you have $(node -v)). Update it from nodejs.org, then run this again." }
  Write-Host 'updating Node.js (HyperFrames needs 22+)'
  Get-App 'OpenJS.NodeJS.LTS' 'Node.js' | Out-Null
  $nv = [int]((node -p "process.versions.node.split('.')[0]") 2>$null)
  if ($nv -lt 22) { throw "reelfx needs Node.js 22 or newer (you have $(node -v)). Install the newest one from https://nodejs.org, then run this again." }
}
Need 'ffmpeg' 'Gyan.FFmpeg' 'FFmpeg'
# a Python 3.10+: the py launcher first (python.exe may be the Microsoft Store stub)
# Every new Windows has a python.exe that is not Python, it only opens the Store: so each one is asked to run, not just looked for.
function Find-Python {
  $own = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'      # where winget puts it, whatever PATH says
  foreach ($c in @(@('py', '-3.12'), @('py', '-3.13'), @('py', '-3.11'), @('py', '-3'), @('python'), @($own), @("$env:ProgramFiles\Python312\python.exe"))) {
    if (-not (Has $c[0])) { continue }
    $v = & $c[0] @($c | Select-Object -Skip 1) -c 'import sys; print(sys.version_info >= (3, 10))' 2>$null
    if ("$v".Trim() -eq 'True') { return ,$c }
  }
}
$py = Find-Python
if (-not $py) {
  $said = Get-App 'Python.Python.3.12' 'Python 3.12'
  $py = Find-Python
  if (-not $py) { throw "Python 3.12 could not be installed. $(Reason $said) Run this again; if it says the same, install Python 3.12 by hand first ($($Pages['python']))." }
}

# Microsoft's C++ runtime: whisper.cpp and the cutout do not start without it, and many PCs do not have it.
function Has-Runtime { -not (@('msvcp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'vcomp140.dll') | Where-Object { -not (Test-Path (Join-Path $env:SystemRoot "System32\$_")) }) }
if (-not (Has-Runtime)) {
  $a = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'arm64' } else { 'x64' }
  $said = Get-App "Microsoft.VCRedist.2015+.$a" 'the Microsoft C++ runtime'
  if (-not (Has-Runtime)) { throw "The Microsoft C++ runtime could not be installed. $(Reason $said) Install it from https://aka.ms/vs/17/release/vc_redist.$a.exe, then run this again." }
}

# whisper.cpp (speech to text): the official Windows build from GitHub, into ~\.reelfx\whisper
$W = Join-Path $HOME '.reelfx\whisper'
$wc = Get-ChildItem $W -Recurse -Filter 'whisper-cli.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
if ((-not (Has 'whisper-cli') -and -not $wc) -or ($env:REELFX_CUDA -eq '1' -and -not (Test-Path (Join-Path $W 'cuda.flag')))) {
  Write-Host 'downloading whisper.cpp'
  $h = @{ 'User-Agent' = 'reelfx-installer' }
  if ($env:GITHUB_TOKEN) { $h['Authorization'] = "Bearer $env:GITHUB_TOKEN" }
  # The newest tagged release sometimes ships no files: take the newest release that has the Windows build.
  # NVIDIA GPU + REELFX_CUDA=1: the CUDA build (about 700 MB, transcribes several times faster). ARM PCs: the ARM build.
  $gpu = [bool](Get-Command nvidia-smi -ErrorAction SilentlyContinue)
  $arm = $env:PROCESSOR_ARCHITECTURE -eq 'ARM64'
  $want = if ($arm) { '^whisper-bin-win-cpu-arm64\.zip$' } elseif ($gpu -and $env:REELFX_CUDA -eq '1') { '^whisper-(bin-win-cuda-12[\d.]*-x64|cublas-12[\d.]*-bin-x64)\.zip$' } else { '^whisper-bin-x64\.zip$' }
  if ($gpu -and -not $arm -and $env:REELFX_CUDA -ne '1') { Write-Host 'NVIDIA GPU found. For faster transcription run this again with $env:REELFX_CUDA=1 (downloads about 700 MB).' }
  # Most people get this known version straight from its address: GitHub's list of releases answers only 60 times an hour per internet
  # address, and phone and home networks share one address between many people.
  $asset = $null
  if ($env:REELFX_CUDA -ne '1') {
    $n = if ($arm) { 'whisper-bin-win-cpu-arm64.zip' } else { 'whisper-bin-x64.zip' }
    $asset = [pscustomobject]@{ name = $n; browser_download_url = "https://github.com/ggml-org/whisper.cpp/releases/download/b5907/$n" }
    try { Invoke-WebRequest $asset.browser_download_url -Method Head -UseBasicParsing -ErrorAction Stop | Out-Null } catch { $asset = $null }
  }
  if (-not $asset) {
    $rels = Invoke-RestMethod 'https://api.github.com/repos/ggml-org/whisper.cpp/releases?per_page=15' -Headers $h -ErrorAction Stop
    $asset = $rels | ForEach-Object { $_.assets } | Where-Object { $_.name -match $want } | Select-Object -First 1
  }
  if (-not $asset) { throw 'Could not find the whisper.cpp Windows download. Get whisper-bin-x64.zip from github.com/ggml-org/whisper.cpp/releases and unzip it into ~\.reelfx\whisper.' }
  Write-Host "whisper.cpp: $($asset.name)"
  if (Test-Path $W) { Remove-Item -Recurse -Force $W }
  New-Item -ItemType Directory -Force $W | Out-Null
  $zip = Join-Path $env:TEMP $asset.name
  foreach ($try in 1..4) {
    try { Invoke-WebRequest $asset.browser_download_url -OutFile $zip -UseBasicParsing -ErrorAction Stop; break }
    catch { if ($try -eq 4) { throw "whisper.cpp could not be downloaded: $($_.Exception.Message) Check your internet connection and run this again." }; Start-Sleep 3 }
  }
  Expand-Archive $zip -DestinationPath $W -Force -ErrorAction Stop
  Remove-Item $zip
  if ($asset.name -match 'cuda|cublas') { Set-Content (Join-Path $W 'cuda.flag') $asset.name }
  $wc = Get-ChildItem $W -Recurse -Filter 'whisper-cli.exe' | Select-Object -First 1
  if (-not $wc) { throw 'whisper.cpp downloaded, but whisper-cli.exe is not in it.' }
}
if ($wc) { Add-UserPath $wc.DirectoryName }

# Python venv with numpy (+ the Claude SDK and MCP for the AI features)
$venv = Join-Path $D '.venv'
$vpy = Join-Path $venv 'Scripts\python.exe'
$good = (Test-Path $vpy) -and ("$(& $vpy -c 'import sys, pip; print(sys.version_info >= (3, 10))' 2>$null)".Trim() -eq 'True')      # run again while the app is open: Windows cannot delete it then
if (-not $good) {
  if (Test-Path $venv) { Remove-Item -Recurse -Force $venv }
  & $py[0] @($py | Select-Object -Skip 1) -m venv $venv
}
if (-not (Test-Path $vpy)) { throw "Could not create a Python venv in $venv." }
& $vpy -m pip install -q --upgrade pip 2>$null | Out-Null
& $vpy -m pip install -q --retries 8 --timeout 30 numpy anthropic mcp
if ($LASTEXITCODE -ne 0) { throw 'pip could not install numpy. Check your internet connection and run this again.' }
Write-Host "python: $(& $vpy --version) -> $venv"

# `reelfx` on PATH: a small launcher in ~\.reelfx\bin
$B = Join-Path $HOME '.reelfx\bin'
New-Item -ItemType Directory -Force $B | Out-Null
# (%USERPROFILE% instead of the folder's name: names with accents or in Hindi do not survive in a .cmd file)
$at = if ($D.StartsWith($HOME, 'OrdinalIgnoreCase')) { '%USERPROFILE%' + $D.Substring($HOME.Length) } else { $D }
Set-Content -Encoding ascii (Join-Path $B 'reelfx.cmd') "@echo off`r`ncall `"$at\bin\reelfx.cmd`" %*"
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
$global:LASTEXITCODE = 0   # doctor already printed what (if anything) is left to fix
Write-Host ''
Write-Host 'reelfx is installed. Open a new terminal and start the editor with:  reelfx app'
