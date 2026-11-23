#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_SRC="${REPO_ROOT}/skills/vehicle-service-scout"
SKILL_NAME="vehicle-service-scout"

CLAUDE_DIR="${HOME}/.claude/skills/${SKILL_NAME}"
GEMINI_CLI_DIR="${HOME}/.gemini/skills/${SKILL_NAME}"
GEMINI_AGY_DIR="${HOME}/.gemini/config/skills/${SKILL_NAME}"
OPENCLAW_DIR="${HOME}/.openclaw/workspace/skills/${SKILL_NAME}"
LOCAL_BIN_LINK="${HOME}/.local/bin/vehicle-scout"

MODE="symlink"
DO_CLAUDE=0
DO_GEMINI=0
DO_OPENCLAW=0
DO_BIN=0
DRY_RUN=0

usage() {
  cat <<EOF
Install Vehicle Service Scout for Claude Code, Gemini (Antigravity & Gemini CLI), OpenClaw, and/or local CLI.

Usage:
  ./install.sh [OPTIONS]

Options:
  --claude     Install skill for Claude Code (~/.claude/skills/${SKILL_NAME})
  --gemini     Install skill for Gemini CLI (~/.gemini/skills/${SKILL_NAME}) and Antigravity (~/.gemini/config/skills/${SKILL_NAME})
  --local      Alias for --gemini
  --openclaw   Install skill for OpenClaw (~/.openclaw/workspace/skills/${SKILL_NAME})
  --bin        Install standalone CLI launcher into ~/.local/bin/vehicle-scout
  --all        Install for Claude Code, Gemini, OpenClaw, and local CLI
  --copy       Copy files instead of symlinking (useful for standalone copies)
  --dry-run    Print actions without modifying the filesystem
  -h, --help   Show this help message
EOF
}

if [[ $# -eq 0 ]]; then
  usage
  exit 0
fi

while [[ $# -gt 0 ]]; do
  case "$1" in
    --claude) DO_CLAUDE=1 ;;
    --gemini|--local) DO_GEMINI=1 ;;
    --openclaw) DO_OPENCLAW=1 ;;
    --bin) DO_BIN=1 ;;
    --all) DO_CLAUDE=1; DO_GEMINI=1; DO_OPENCLAW=1; DO_BIN=1 ;;
    --copy) MODE="copy" ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage; exit 1 ;;
  esac
  shift
done

install_skill_dir() {
  local dest="$1"
  local parent
  parent="$(dirname "$dest")"
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[dry-run] Would ${MODE} ${SKILL_SRC} -> ${dest}"
    return
  fi
  mkdir -p "$parent"
  rm -rf "$dest"
  if [[ "$MODE" == "copy" ]]; then
    cp -R "$SKILL_SRC" "$dest"
    find "$dest" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
    echo "Copied skill to: ${dest}"
  else
    ln -s "$SKILL_SRC" "$dest"
    echo "Symlinked skill: ${dest} -> ${SKILL_SRC}"
  fi
}

install_cli_bin() {
  local target="${SKILL_SRC}/scripts/scout.py"
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[dry-run] Would link ${LOCAL_BIN_LINK} -> ${target}"
    return
  fi
  mkdir -p "$(dirname "$LOCAL_BIN_LINK")"
  chmod +x "$target"
  ln -sf "$target" "$LOCAL_BIN_LINK"
  echo "Installed CLI command: ${LOCAL_BIN_LINK}"
}

if [[ "$DO_CLAUDE" -eq 1 ]]; then
  install_skill_dir "$CLAUDE_DIR"
  echo "  -> Invoke in Claude Code with /vehicle-service-scout or natural language."
fi

if [[ "$DO_GEMINI" -eq 1 ]]; then
  install_skill_dir "$GEMINI_CLI_DIR"
  install_skill_dir "$GEMINI_AGY_DIR"
  echo "  -> Discovered automatically by Gemini CLI (~/.gemini/skills) and Antigravity (~/.gemini/config/skills)."
fi

if [[ "$DO_OPENCLAW" -eq 1 ]]; then
  install_skill_dir "$OPENCLAW_DIR"
  echo "  -> Verify in OpenClaw with: openclaw skills list"
  echo "  -> Invoke in OpenClaw chat with: /skill ${SKILL_NAME}"
fi

if [[ "$DO_BIN" -eq 1 ]]; then
  install_cli_bin
  echo "  -> Ensure ~/.local/bin is in your PATH, then run: vehicle-scout catalog"
fi
