#!/usr/bin/env node
// Starts the reelfx MCP server for the Claude Code plugin, the same way on macOS, Linux and Windows.
// Uses this folder's .venv, and makes it on the first run (Python packages only: ffmpeg, whisper.cpp and Node come from
// the reelfx installer; the doctor tool says what is missing). Anything printed here goes to stderr: stdout is the MCP channel.
const { spawn, spawnSync } = require('child_process');
const path = require('path');
const fs = require('fs');

const root = path.resolve(__dirname, '..');
const win = process.platform === 'win32';
const venvPy = path.join(root, '.venv', win ? 'Scripts' : 'bin', win ? 'python.exe' : 'python');
const ok = (cmd, args) => { try { return spawnSync(cmd, args, { stdio: 'ignore', shell: win }).status === 0; } catch { return false; } };

if (!fs.existsSync(venvPy)) {
  const cands = win ? [['py', ['-3.12']], ['py', ['-3']], ['python', []]] : [['python3.12', []], ['python3', []], ['python', []]];
  const base = cands.find(([c, a]) => ok(c, [...a, '-c', 'import sys; sys.exit(sys.version_info < (3, 10))']));
  if (!base) {
    console.error('reelfx: needs Python 3.10 or newer. Run the reelfx installer first: https://github.com/igennova/reelfx#install');
    process.exit(1);
  }
  console.error('reelfx: first run, installing its Python packages (about a minute)...');
  spawnSync(base[0], [...base[1], '-m', 'venv', path.join(root, '.venv')], { stdio: ['ignore', 2, 2], shell: win });
  spawnSync(venvPy, ['-m', 'pip', 'install', '-q', 'numpy', 'anthropic', 'mcp'], { stdio: ['ignore', 2, 2] });
}
const env = { ...process.env, PYTHONPATH: root + path.delimiter + (process.env.PYTHONPATH || ''), PYTHONUTF8: '1' };
const p = spawn(venvPy, ['-X', 'utf8', '-m', 'reelfx.cli', 'mcp'], { stdio: 'inherit', env, cwd: root });
p.on('exit', (code) => process.exit(code ?? 0));
