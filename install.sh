#!/bin/sh
# reelfx installer. One command, from anywhere:
#   curl -fsSL https://raw.githubusercontent.com/igennova/reelfx/main/install.sh | sh
# It clones reelfx to ~/reelfx (or $REELFX_DIR), installs ffmpeg / whisper-cpp / node with Homebrew if they're missing
# (and Homebrew itself on a Mac that has none, or an Intel one on an Apple chip),
# makes a Python venv, puts `reelfx` on your PATH, links the agent skills, and downloads a Whisper model.
set -e

NET="This looks like your internet dropped the download. Run the same command again (it picks up where it stopped). If it keeps failing, try another network (a phone hotspot works) or a VPN: some networks block download servers."
DROP='connection|timed out|timeout|temporary failure|could not fetch|network|ssl|reset by peer|no matching distribution|max retries'       # what pip says
BDROP='curl: \([0-9]+\)|connection (was )?(reset|refused|timed out)|timed out|could(n.t| not) (connect|resolve)|reset by peer|failed to download|SSL_(connect|read|ERROR)'      # what Homebrew says ("ssl" alone is also a package)
ISSUES="https://github.com/igennova/reelfx/issues"

# ---- Homebrew on a Mac. It is what installs ffmpeg and the rest, so when it is missing, or is the Intel one copied over from an
#      older Mac (an Apple chip answers "Bad CPU type in executable"), the right one is installed here. Nobody has to know about it.
APPLE="${REELFX_BREW_PREFIX:-/opt/homebrew}"
mac() { [ "$(uname -s)" = Darwin ]; }
apple_chip() { [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; }      # true in a Rosetta terminal too, where uname says x86_64
brew_ok() { command -v brew >/dev/null 2>&1 && brew --version >/dev/null 2>&1; }
use_apple_brew() { PATH="$APPLE/bin:$APPLE/sbin:$PATH"; export PATH; hash -r 2>/dev/null || true; }
if mac && apple_chip; then
  if [ -x "$APPLE/bin/brew" ]; then use_apple_brew; fi
  brew() { arch -arm64 "$APPLE/bin/brew" "$@"; }                            # never the Intel one
  brew_ok() { [ -x "$APPLE/bin/brew" ]; }
fi

get_brew() {
  brew_ok && return 0
  mac || return 1
  if ! apple_chip; then
    echo "reelfx: this Mac has an Intel chip, and Homebrew does not support those any more, so reelfx cannot install$1 for you."
    echo "Install by hand: ffmpeg (https://ffmpeg.org/download.html), Node 22 (https://nodejs.org), Python 3.12 (https://www.python.org/downloads/) and whisper.cpp (https://github.com/ggml-org/whisper.cpp), then run this again."
    return 1
  fi
  echo
  if [ -x "${REELFX_OLD_BREW:-/usr/local/bin/brew}" ]; then echo "Your Mac has an Apple chip, but its Homebrew is the old Intel one (it usually comes along from an older Mac). Installing the right one next to it; nothing of yours is removed."
  else echo "reelfx uses Homebrew, the free Mac installer, to get what it needs. Installing it now."; fi
  xcode-select -p >/dev/null 2>&1 || echo "Apple's command line tools come with it. That is a big download: it can take 10 minutes or more."
  if ! sudo -n true 2>/dev/null; then
    echo "It asks for your Mac password once. Nothing shows while you type it: that is normal. Type it and press Return."
    sudo -v </dev/tty || { echo; echo "reelfx: Homebrew could not be installed without the password of an admin of this Mac. Ask the person who set it up, then run this again."; return 1; }
  fi
  # (</dev/null below: under curl | sh the rest of this script is on stdin, and a program that reads it would eat it)
  ( while sudo -n -v 2>/dev/null; do sleep 45; kill -0 $$ 2>/dev/null || exit; done ) & keep=$!      # long downloads: do not ask again half-way
  B="$(mktemp -d)"
  if curl -fsSL --retry 3 --connect-timeout 20 https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh -o "$B/brew.sh"; then
    { NONINTERACTIVE=1 arch -arm64 /bin/bash "$B/brew.sh" </dev/null 2>&1 || true; } | tee "$B/log"
  else echo "$NET"; fi
  { kill "$keep" && wait "$keep"; } 2>/dev/null || true
  if [ ! -x "$APPLE/bin/brew" ]; then
    echo; echo "reelfx: Homebrew could not be installed."
    if [ -f "$B/log" ]; then if grep -qiE "$BDROP" "$B/log"; then echo "$NET"; else tail -n 4 "$B/log" | sed 's/^/  | /'; echo "Send these lines to $ISSUES"; fi; fi
    rm -rf "$B"; return 1
  fi
  rm -rf "$B"; use_apple_brew
  # new terminals find it too, before the old one
  P="$HOME/.zprofile"; grep -qs "$APPLE/bin/brew shellenv" "$P" || printf '\n# Homebrew (added by the reelfx installer)\neval "$(%s/bin/brew shellenv)"\n' "$APPLE" >> "$P"
  echo "Homebrew is ready."; echo
}

# Run through curl | sh: there's no repo next to this script yet, so clone it and run the real installer from there.
D="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
if [ ! -f "$D/bin/reelfx" ]; then
  R="${REELFX_DIR:-$HOME/reelfx}"
  if mac && ! xcode-select -p >/dev/null 2>&1; then get_brew " git" || exit 1; fi        # a new Mac has no git until Apple's tools are in
  command -v git >/dev/null || { echo "reelfx: git is missing. Install it, then run this again."; exit 1; }
  if [ -d "$R/.git" ]; then echo "updating $R"; git -C "$R" pull --ff-only -q; else echo "downloading reelfx -> $R"; git clone -q --depth 1 https://github.com/igennova/reelfx.git "$R" || { echo "$NET"; exit 1; }; fi
  exec sh "$R/install.sh"
fi

# brew install, tried twice: a dropped connection mid-download is the usual failure, and a second try reuses what was fetched.
# The internet is blamed only when it was the internet.
brew_try() { { brew install "$@" </dev/null 2>&1 && : > "$BL.ok"; } | tee "$BL"; [ -f "$BL.ok" ]; }
brew_get() {
  BL="$(mktemp)"; rm -f "$BL.ok"
  brew_try "$@" && { rm -f "$BL" "$BL.ok"; return 0; }
  echo; echo "reelfx: Homebrew could not install $*. Trying once more..."; sleep "${REELFX_WAIT:-3}"
  brew_try "$@" && { rm -f "$BL" "$BL.ok"; return 0; }
  echo; echo "reelfx: Homebrew still could not install $*."
  if grep -qiE "$BDROP" "$BL"; then echo "$NET"
  else echo "What it said:"; grep -iE 'error|cannot|failed' "$BL" | tail -n 4 | sed 's/^/  | /'; echo "Run this again. If it says the same, send these lines to $ISSUES"; fi
  rm -f "$BL"; exit 1
}

# System tools. What is missing, or is there but does not run (made for another chip), is installed with Homebrew.
need=""
ffmpeg -version >/dev/null 2>&1 || need="$need ffmpeg"
whisper-cli --help >/dev/null 2>&1 || need="$need whisper-cpp"
v="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"             # HyperFrames needs Node 22+
if [ "${v:-0}" -lt 22 ] || ! command -v npx >/dev/null; then need="$need node"; fi
if [ -n "$need" ]; then
  if mac; then get_brew "$need" || exit 1; fi
  if brew_ok; then echo "installing:$need"; brew_get $need; hash -r 2>/dev/null || true
  else echo "reelfx needs:$need (Node 22 or newer). Install them, then run this again."; exit 1; fi
fi
# Captions in exports need an ffmpeg built with libass. Homebrew's plain ffmpeg dropped it in 8.0; ffmpeg-full has it
# (installed beside it, reelfx finds it by itself).
if brew_ok && ! ffmpeg -hide_banner -filters 2>/dev/null | grep -q " subtitles " \
   && [ ! -x "$(brew --prefix)/opt/ffmpeg-full/bin/ffmpeg" ]; then
  echo "installing ffmpeg-full (your ffmpeg cannot draw captions)"; brew_get ffmpeg-full
fi

# Python 3.10 or newer. macOS comes with 3.9, so with Homebrew get 3.12 when there is none (it lands in Homebrew's bin, on the PATH).
pythons="${REELFX_PYTHON:-} python3.13 python3.12 python3.11 python3.10 python3.14 python3"
new_enough() { for py in $pythons; do command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null && return 0; done; return 1; }
if ! new_enough; then
  if mac; then get_brew " python" || exit 1; fi
  if brew_ok; then echo "installing: python 3.12 (your Mac has $(python3 --version 2>/dev/null || echo 'no Python'); reelfx needs 3.10 or newer)"; brew_get python@3.12
    pythons="$pythons $(brew --prefix)/bin/python3.12"
  else echo "reelfx needs Python 3.10 or newer (you have $(python3 --version 2>/dev/null || echo 'none')). Install Python 3.12 from https://www.python.org/downloads/ or Homebrew (https://brew.sh), then run this again."; exit 1; fi
fi

# A venv with reelfx's packages. Very new Pythons sometimes ship a broken ensurepip, so the next one is tried if one fails.
# pip retries dropped connections itself; what it says is kept, so a failure shows the real reason.
LOG="$D/install-python.log"; : > "$LOG"
rm -rf "$D/.venv"
for py in $pythons; do
  command -v "$py" >/dev/null 2>&1 || continue
  "$py" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null || continue
  echo "setting up python ($("$py" --version 2>&1)), downloading numpy and friends..."
  if "$py" -m venv "$D/.venv" >>"$LOG" 2>&1 && "$D/.venv/bin/python" -m pip install -q --retries 8 --timeout 30 numpy anthropic mcp >>"$LOG" 2>&1; then
    echo "python: $("$D/.venv/bin/python" --version) -> $D/.venv"; rm -f "$LOG"; break
  fi
  rm -rf "$D/.venv"
  grep -qiE "$DROP" "$LOG" && break                       # the network, not this Python: another one would fail the same way
done
if ! "$D/.venv/bin/python" -c 'import numpy' 2>/dev/null; then
  echo; echo "reelfx: could not set up Python. What went wrong:"; grep -v '^WARNING: Retrying' "$LOG" | tail -n 4 | sed 's/^/  | /'
  if grep -qiE "$DROP" "$LOG"; then echo; echo "$NET"
  else echo; echo "The whole message is in $LOG. Send it to the reelfx issues page: $ISSUES"; fi
  exit 1
fi

mkdir -p "$HOME/.local/bin" && ln -sf "$D/bin/reelfx" "$HOME/.local/bin/reelfx"
mkdir -p "$HOME/.claude/skills"
for s in "$D"/skills/*/; do ln -sfn "$s" "$HOME/.claude/skills/$(basename "$s")"; done

# Checks everything and downloads a Whisper model (~1.6 GB, once) if none is found.
"$D/bin/reelfx" doctor --fix || true

# `reelfx` works in every new terminal: nothing to paste.
case ":$PATH:" in *":$HOME/.local/bin:"*) echo; echo "reelfx is installed. Start the editor with:  reelfx app";; *)
  case "${SHELL:-}" in */zsh) RC="$HOME/.zshrc";; */bash) if mac; then RC="$HOME/.bash_profile"; else RC="$HOME/.bashrc"; fi;; *) if mac; then RC="$HOME/.zshrc"; else RC="$HOME/.profile"; fi;; esac
  if ! grep -qs '\.local/bin' "$RC"; then printf '\n# reelfx\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$RC"; fi
  echo; echo "reelfx is installed. Open a NEW terminal window and start the editor with:  reelfx app"
  echo "(or in this window:  ~/.local/bin/reelfx app)";;
esac
