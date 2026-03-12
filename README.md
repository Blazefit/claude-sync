# Claude Code Sync

Keeps multiple Claude Code machines in sync — memory, plans, and session summaries — using a private GitHub Gist as the backend.

## What Gets Synced

| Data | Description |
|------|-------------|
| **Memory files** | MEMORY.md and topic files (e.g., siteground.md) from all projects |
| **Plans** | Implementation plans from ~/.claude/plans/ |
| **Session summaries** | Key takeaways Claude writes before each push |

## Requirements

- [GitHub CLI (`gh`)](https://cli.github.com/) installed and authenticated (`gh auth login`)
- Python 3.6+

## Install

### 1. Copy the files

Copy the `sync` folder into your Claude config:

```
~/.claude/skills/sync/
├── SKILL.md
├── README.md
└── scripts/
    └── sync.py
```

On Windows, `~` means `C:\Users\YourName`.

### 2. Add to your CLAUDE.md

Create or edit `~/.claude/CLAUDE.md` and add:

```markdown
## Sync Tool

A cross-machine sync tool is available at `~/.claude/skills/sync/scripts/sync.py`. When the user says `/sync` or asks to sync, push, pull, or check status across machines, use this tool:

python ~/.claude/skills/sync/scripts/sync.py <command>

Commands: `setup`, `setup-join <gist-id> [name]`, `push`, `pull [--merge]`, `status`

**Before pushing**, write a session summary to the current project's `session-log.md` in its memory directory. Summarize key decisions, work done, and next steps as a timestamped entry (3-8 bullets). Then run the push command.

**After pulling with --merge**, read the remote `session-log.md` and brief the user on what the other machine worked on.
```

This tells Claude about the sync tool in every conversation.

### 3. Set up sync

**First machine (creates the sync):**

```bash
python ~/.claude/skills/sync/scripts/sync.py setup my-desktop
```

This creates a private GitHub Gist and gives you a Gist ID. Save it.

**Second machine (joins the sync):**

```bash
python ~/.claude/skills/sync/scripts/sync.py setup-join YOUR_GIST_ID my-laptop
```

Replace `YOUR_GIST_ID` with the ID from step above.

## Usage

### In Claude Code (recommended)

Just tell Claude what you want:

- **"sync push"** — Claude summarizes the session, then pushes everything
- **"sync pull"** — Claude pulls remote updates and tells you what changed
- **"sync status"** — Shows all connected machines

### From the command line (also works)

```bash
# Push your current state
python ~/.claude/skills/sync/scripts/sync.py push

# See what other machines have
python ~/.claude/skills/sync/scripts/sync.py pull

# Merge remote changes into your local files
python ~/.claude/skills/sync/scripts/sync.py pull --merge

# Check all machines
python ~/.claude/skills/sync/scripts/sync.py status
```

## How It Works

1. A **private GitHub Gist** stores everyone's data (only your GitHub account can see it)
2. Each machine gets a name (like "desktop" or "laptop") and pushes its state as a JSON file in the gist
3. Memory files, plans, and session logs are the sync payload
4. When you pull, you see what differs and choose whether to merge

## Typical Workflow

```
Desktop: finish working → "sync push" → Claude writes session summary + pushes
  ↓
Laptop:  start working → "sync pull" → Claude shows what desktop did
  ↓
Laptop:  finish working → "sync push"
  ↓
Desktop: next day → "sync pull" → picks up where laptop left off
```

## Files

| File | Purpose |
|------|---------|
| `~/.claude/sync-config.json` | Your gist ID and machine name |
| `~/.claude/skills/sync/scripts/sync.py` | The sync script |
| `~/.claude/skills/sync/SKILL.md` | Tells Claude how to use the tool |
| `~/.claude/CLAUDE.md` | Makes Claude aware of sync in every session |

## Troubleshooting

**"Not configured"** — Run setup or setup-join first.

**"gh api error"** — Make sure `gh` is authenticated: `gh auth status`

**Want to start fresh?** — Delete `~/.claude/sync-config.json` and run setup again. The old gist stays on GitHub but won't be used.

**Change machine name?** — Edit `~/.claude/sync-config.json` and change the `machine_name` field.
