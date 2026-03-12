#!/bin/bash
# Claude Code Sync - Installer
# Run: bash install.sh [setup|join GIST_ID] [machine-name]

set -e

CLAUDE_DIR="$HOME/.claude"
SKILL_DIR="$CLAUDE_DIR/skills/sync"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "=== Claude Code Sync Installer ==="
echo ""

# Check prerequisites
if ! command -v gh &> /dev/null; then
    echo "ERROR: GitHub CLI (gh) is not installed."
    echo "Install it: https://cli.github.com/"
    exit 1
fi

if ! gh auth status &> /dev/null 2>&1; then
    echo "ERROR: GitHub CLI is not authenticated."
    echo "Run: gh auth login"
    exit 1
fi

if ! command -v python &> /dev/null && ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed."
    exit 1
fi

# Determine python command
PYTHON="python"
if ! command -v python &> /dev/null; then
    PYTHON="python3"
fi

# Install skill files
echo "Installing sync skill..."
mkdir -p "$SKILL_DIR/scripts"
cp "$SCRIPT_DIR/sync.py" "$SKILL_DIR/scripts/sync.py"
cp "$SCRIPT_DIR/SKILL.md" "$SKILL_DIR/SKILL.md"
cp "$SCRIPT_DIR/README.md" "$SKILL_DIR/README.md"
echo "  Installed to: $SKILL_DIR"

# Add to CLAUDE.md
CLAUDE_MD="$CLAUDE_DIR/CLAUDE.md"
SYNC_BLOCK='## Sync Tool

A cross-machine sync tool is available at `~/.claude/skills/sync/scripts/sync.py`. When the user says `/sync` or asks to sync, push, pull, or check status across machines, use this tool:

```bash
python ~/.claude/skills/sync/scripts/sync.py <command>
```

Commands: `setup`, `setup-join <gist-id> [name]`, `push`, `pull [--merge]`, `status`

**Before pushing**, write a session summary to the current project'\''s `session-log.md` in its memory directory. Summarize key decisions, work done, and next steps as a timestamped entry (3-8 bullets). Then run the push command.

**After pulling with --merge**, read the remote `session-log.md` and brief the user on what the other machine worked on.'

if [ -f "$CLAUDE_MD" ]; then
    if grep -q "Sync Tool" "$CLAUDE_MD"; then
        echo "  CLAUDE.md already has sync instructions, skipping."
    else
        echo "" >> "$CLAUDE_MD"
        echo "$SYNC_BLOCK" >> "$CLAUDE_MD"
        echo "  Added sync instructions to existing CLAUDE.md"
    fi
else
    echo "# User Instructions" > "$CLAUDE_MD"
    echo "" >> "$CLAUDE_MD"
    echo "$SYNC_BLOCK" >> "$CLAUDE_MD"
    echo "  Created CLAUDE.md with sync instructions"
fi

echo ""

# Handle setup commands
MODE="${1:-}"
GIST_ID="${2:-}"
MACHINE_NAME="${3:-}"

if [ "$MODE" = "setup" ]; then
    echo "Creating new sync..."
    $PYTHON "$SKILL_DIR/scripts/sync.py" setup $MACHINE_NAME
elif [ "$MODE" = "join" ]; then
    if [ -z "$GIST_ID" ]; then
        echo "Usage: bash install.sh join <gist-id> [machine-name]"
        exit 1
    fi
    echo "Joining existing sync..."
    $PYTHON "$SKILL_DIR/scripts/sync.py" setup-join "$GIST_ID" $MACHINE_NAME
else
    echo "Install complete! Next steps:"
    echo ""
    echo "  First machine (create new sync):"
    echo "    bash install.sh setup my-desktop"
    echo ""
    echo "  Other machines (join existing sync):"
    echo "    bash install.sh join YOUR_GIST_ID my-laptop"
    echo ""
    echo "  Or run the script directly:"
    echo "    python ~/.claude/skills/sync/scripts/sync.py setup my-desktop"
fi
