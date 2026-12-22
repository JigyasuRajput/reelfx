#!/bin/sh
# reelfx installer. One command, from anywhere:
#   curl -fsSL https://raw.githubusercontent.com/igennova/reelfx/main/install.sh | sh
# It clones reelfx to ~/reelfx (or $REELFX_DIR), installs ffmpeg / whisper-cpp / node with Homebrew if they're missing,
# makes a Python venv, puts `reelfx` on your PATH, links the agent skills, and downloads a Whisper model.
set -e

# Run through curl | sh: there's no repo next to this script yet, so clone it and run the real installer from there.
D="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
if [ ! -f "$D/bin/reelfx" ]; then
  R="${REELFX_DIR:-$HOME/reelfx}"
  command -v git >/dev/null || { echo "reelfx: git is missing. Install Xcode command line tools: xcode-select --install"; exit 1; }
  if [ -d "$R/.git" ]; then echo "updating $R"; git -C "$R" pull --ff-only -q; else echo "downloading reelfx -> $R"; git clone -q --depth 1 https://github.com/igennova/reelfx.git "$R"; fi
  exec sh "$R/install.sh"
fi

NET="This looks like your internet dropped the download. Run the same command again (it picks up where it stopped). If it keeps failing, try another network (a phone hotspot works) or a VPN: some networks block download servers."

# brew install, tried twice: a dropped connection mid-download is the usual failure, and a second try reuses what was fetched.
brew_get() {
  brew install "$@" && return 0
  echo; echo "reelfx: Homebrew could not install $*. Trying once more..."; sleep 3
  brew install "$@" && return 0
  echo; echo "reelfx: Homebrew still could not install $*."; echo "$NET"; exit 1
}

# System tools. On macOS with Homebrew, install whatever is missing; otherwise say what to install.
need=""
command -v ffmpeg >/dev/null || need="$need ffmpeg"
command -v whisper-cli >/dev/null || need="$need whisper-cpp"
command -v npx >/dev/null || need="$need node"
# HyperFrames needs Node 22+
if command -v node >/dev/null && [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]; then
  if command -v brew >/dev/null && brew list node >/dev/null 2>&1; then echo "upgrading node (HyperFrames needs 22+)"; brew upgrade node || brew upgrade node || { echo "$NET"; exit 1; };
  else echo "reelfx needs Node 22 or newer (you have $(node -v)). Update it from https://nodejs.org, then run this again."; exit 1; fi
fi
if [ -n "$need" ]; then
  if command -v brew >/dev/null; then echo "installing:$need"; brew_get $need;
  else echo "reelfx needs:$need. Install them (https://brew.sh on macOS), then run this again."; exit 1; fi
fi
# Captions in exports need an ffmpeg built with libass. Homebrew's plain ffmpeg dropped it in 8.0; ffmpeg-full has it
# (installed beside it, reelfx finds it by itself).
if command -v brew >/dev/null && ! ffmpeg -hide_banner -filters 2>/dev/null | grep -q " subtitles " \
   && [ ! -x "$(brew --prefix)/opt/ffmpeg-full/bin/ffmpeg" ]; then
  echo "installing ffmpeg-full (your ffmpeg cannot draw captions)"; brew_get ffmpeg-full
fi

# Python 3.10 or newer. macOS comes with 3.9, so with Homebrew get 3.12 when there is none (it lands in Homebrew's bin, on the PATH).
pythons="${REELFX_PYTHON:-} python3.13 python3.12 python3.11 python3.10 python3.14 python3"
new_enough() { for py in $pythons; do command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null && return 0; done; return 1; }
if ! new_enough; then
  if command -v brew >/dev/null; then echo "installing: python 3.12 (your Mac has $(python3 --version 2>/dev/null || echo 'no Python'); reelfx needs 3.10 or newer)"; brew_get python@3.12
    pythons="$pythons $(brew --prefix)/bin/python3.12"
  else echo "reelfx needs Python 3.10 or newer (you have $(python3 --version 2>/dev/null || echo 'none')). Install Python 3.12 from https://www.python.org/downloads/ or Homebrew (https://brew.sh), then run this again."; exit 1; fi
fi

# A venv with reelfx's packages. Very new Pythons sometimes ship a broken ensurepip, so the next one is tried if one fails.
# pip retries dropped connections itself; what it says is kept, so a failure shows the real reason.
LOG="$D/install-python.log"; : > "$LOG"
DROP='connection|timed out|timeout|temporary failure|could not fetch|network|ssl|reset by peer|no matching distribution|max retries'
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
  else echo; echo "The whole message is in $LOG. Send it to the reelfx issues page: https://github.com/igennova/reelfx/issues"; fi
  exit 1
fi

mkdir -p "$HOME/.local/bin" && ln -sf "$D/bin/reelfx" "$HOME/.local/bin/reelfx"
mkdir -p "$HOME/.claude/skills"
for s in "$D"/skills/*/; do ln -sfn "$s" "$HOME/.claude/skills/$(basename "$s")"; done

# Checks everything and downloads a Whisper model (~1.6 GB, once) if none is found.
"$D/bin/reelfx" doctor --fix || true

case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *)
  echo; echo "Add reelfx to your PATH (once):"; echo "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc && source ~/.zshrc";;
esac
echo; echo "reelfx is installed. Start the editor with:  reelfx app"
