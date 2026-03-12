---
name: sync
description: "Syncs Claude Code project memory, plans, and session summaries across multiple machines using a shared GitHub Gist. Use this skill whenever the user mentions syncing between computers, pushing/pulling project context, sharing memory across machines, keeping Claude Code instances updated, or checking what another machine has been working on. Trigger on: /sync, 'sync my machines', 'push updates', 'pull from other computer', 'what has my laptop been working on', or any mention of cross-machine coordination for Claude Code."
---

# Claude Code Sync

Keeps multiple Claude Code machines in sync by sharing project memory, plans, and session summaries through a private GitHub Gist.

## What Gets Synced

- **Memory files** — `~/.claude/projects/*/memory/` (MEMORY.md, topic files, session logs)
- **Plans** — `~/.claude/plans/*.md` (implementation plans from planning sessions)
- **Session summaries** — Key takeaways from each chat, written to memory before pushing

## Prerequisites

- `gh` CLI installed and authenticated
- Python 3.6+

## The Script

All operations go through the helper script bundled with this skill:

```
python "{skill_path}/scripts/sync.py" <command> [args]
```

Replace `{skill_path}` with the actual path to this skill's directory.

## Commands

### `/sync setup` — First-time configuration

Ask the user two things:
1. **New sync or joining?** If new, run `setup [machine-name]`. If joining an existing sync, they need the gist ID from their other machine — run `setup-join <gist-id> [machine-name]`.
2. **Machine name?** Suggest a short friendly name like "desktop", "laptop", "work-pc". Defaults to hostname if not specified.

```bash
# New sync (first machine)
python "path/to/sync.py" setup laptop

# Join existing sync (second+ machine)
python "path/to/sync.py" setup-join abc123def456 desktop
```

After setup, share the gist ID with the user so they can connect their other machines.

### `/sync push` — Upload everything

**Before running the script**, write a session summary. This is the key step that captures what happened in the current conversation:

1. Reflect on the current conversation and identify the key points — decisions made, problems solved, features built, important context discovered, and any next steps.

2. Write these as a concise timestamped entry appended to the current project's `session-log.md`:

   ```
   ~/.claude/projects/{current-project}/memory/session-log.md
   ```

   Format each entry like this:
   ```markdown
   ## [date] - [machine-name] - [brief title]
   - Key point 1
   - Key point 2
   - Next steps or open questions
   ```

   If the file doesn't exist, create it with a `# Session Log` header. Always append — never overwrite previous entries. Keep each entry to 3-8 bullet points. Focus on things the other machine needs to know to pick up where this one left off.

3. Then run the push script:
   ```bash
   python "path/to/sync.py" push
   ```

Report what was synced (memory files, plans, session summary).

### `/sync pull` — See and merge remote updates

```bash
# Preview changes (read-only)
python "path/to/sync.py" pull

# Actually merge remote memory and plans into local files
python "path/to/sync.py" pull --merge
```

Always run without `--merge` first so the user can see what would change. Then ask if they want to merge. If yes, run again with `--merge`.

After merging, read the remote `session-log.md` entries and give the user a brief summary of what the other machine(s) worked on — this is the "catch up" moment.

### `/sync status` — Overview of all machines

```bash
python "path/to/sync.py" status
```

Shows all connected machines, last sync times, and which projects each has.

### `/sync` (no args) — Smart default

Run `status` first to show the current state, then ask what the user wants to do.

## Important Notes

- The gist is **private** — only the authenticated GitHub account can see it
- Pull with `--merge` overwrites local files with remote versions — the user should review diffs first
- Each machine is identified by its configured name, not hostname
- Session summaries accumulate over time in `session-log.md` — this becomes a useful project history
- The skill works from **any** Claude Code session regardless of which project directory you're in
