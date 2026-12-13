#!/bin/sh
# reelfx installer. One command, from anywhere:
#   curl -fsSL https://raw.githubusercontent.com/igennova/reelfx/main/install.sh | sh
# It clones reelfx to ~/reelfx (or $REELFX_HOME), installs ffmpeg / whisper-cpp / node with Homebrew if they're missing,
# makes a Python venv, puts `reelfx` on your PATH, links the agent skills, and downloads a Whisper model.
set -e

# Run through curl | sh: there's no repo next to this script yet, so clone it and run the real installer from there.
D="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
if [ ! -f "$D/bin/reelfx" ]; then
  R="${REELFX_HOME:-$HOME/reelfx}"
  command -v git >/dev/null || { echo "reelfx: git is missing. Install Xcode command line tools: xcode-select --install"; exit 1; }
  if [ -d "$R/.git" ]; then echo "updating $R"; git -C "$R" pull --ff-only -q; else echo "downloading reelfx -> $R"; git clone -q --depth 1 https://github.com/igennova/reelfx.git "$R"; fi
  exec sh "$R/install.sh"
fi

# System tools. On macOS with Homebrew, install whatever is missing; otherwise say what to install.
need=""
command -v ffmpeg >/dev/null || need="$need ffmpeg"
command -v whisper-cli >/dev/null || need="$need whisper-cpp"
command -v npx >/dev/null || need="$need node"
# HyperFrames needs Node 22+
if command -v node >/dev/null && [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]; then
  if command -v brew >/dev/null && brew list node >/dev/null 2>&1; then echo "upgrading node (HyperFrames needs 22+)"; brew upgrade node;
  else echo "reelfx needs Node 22 or newer (you have $(node -v)). Update it from https://nodejs.org, then run this again."; exit 1; fi
fi
if [ -n "$need" ]; then
  if command -v brew >/dev/null; then echo "installing:$need"; brew install $need;
  else echo "reelfx needs:$need. Install them (https://brew.sh on macOS), then run this again."; exit 1; fi
fi

# Pick a Python that can build a venv with pip (very new releases sometimes ship a broken ensurepip).
rm -rf "$D/.venv"
for py in ${REELFX_PYTHON:-} python3.13 python3.12 python3.11 python3.10 python3.14 python3; do
  command -v "$py" >/dev/null 2>&1 || continue
  "$py" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null || continue
  if "$py" -m venv "$D/.venv" >/dev/null 2>&1 && "$D/.venv/bin/python" -m pip -q install numpy anthropic mcp >/dev/null 2>&1; then
    echo "python: $("$D/.venv/bin/python" --version) -> $D/.venv"; break
  fi
  rm -rf "$D/.venv"
done
"$D/.venv/bin/python" -c 'import numpy' 2>/dev/null || { echo "reelfx: could not create a Python 3.10+ venv with numpy. Install Python 3.12 (brew install python@3.12) or set REELFX_PYTHON."; exit 1; }

mkdir -p "$HOME/.local/bin" && ln -sf "$D/bin/reelfx" "$HOME/.local/bin/reelfx"
mkdir -p "$HOME/.claude/skills"
for s in "$D"/skills/*/; do ln -sfn "$s" "$HOME/.claude/skills/$(basename "$s")"; done

# Checks everything and downloads a Whisper model (~1.6 GB, once) if none is found.
"$D/bin/reelfx" doctor --fix || true

case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *)
  echo; echo "Add reelfx to your PATH (once):"; echo "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc && source ~/.zshrc";;
esac
echo; echo "reelfx is installed. Start the editor with:  reelfx app"
