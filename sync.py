#!/usr/bin/env python3
"""Claude Code Sync - Syncs project memory across machines via GitHub Gist."""

import json
import os
import subprocess
import sys
import socket
import tempfile
from datetime import datetime, timezone
from pathlib import Path

CONFIG_PATH = Path.home() / ".claude" / "sync-config.json"
CLAUDE_DIR = Path.home() / ".claude"
PROJECTS_DIR = CLAUDE_DIR / "projects"
PLANS_DIR = CLAUDE_DIR / "plans"


def get_config():
    """Load sync config, or return None if not configured."""
    if not CONFIG_PATH.exists():
        return None
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_config(config):
    """Save sync config to disk."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def gh_api(endpoint, method="GET", data=None):
    """Call the GitHub API via gh CLI."""
    cmd = ["gh", "api", endpoint]
    if method != "GET":
        cmd.extend(["-X", method])

    tmp_path = None
    if data:
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        )
        json.dump(data, tmp)
        tmp.close()
        tmp_path = tmp.name
        cmd.extend(["--input", tmp_path])

    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    finally:
        if tmp_path:
            os.unlink(tmp_path)

    if result.returncode != 0:
        raise RuntimeError(f"gh api error: {result.stderr.strip()}")

    if result.stdout.strip():
        return json.loads(result.stdout)
    return None


def gather_memory():
    """Scan all projects for memory files and return them as a dict."""
    projects = {}

    if not PROJECTS_DIR.exists():
        return projects

    for project_dir in sorted(PROJECTS_DIR.iterdir()):
        if not project_dir.is_dir():
            continue

        memory_dir = project_dir / "memory"
        if not memory_dir.exists():
            continue

        memory_files = {}
        for mem_file in sorted(memory_dir.iterdir()):
            if mem_file.is_file():
                try:
                    memory_files[mem_file.name] = mem_file.read_text(encoding="utf-8")
                except Exception:
                    pass

        if memory_files:
            projects[project_dir.name] = {"memory": memory_files}

    return projects


def gather_plans():
    """Scan ~/.claude/plans/ for plan files and return them as a dict."""
    plans = {}

    if not PLANS_DIR.exists():
        return plans

    for plan_file in sorted(PLANS_DIR.iterdir()):
        if plan_file.is_file() and plan_file.suffix == ".md":
            try:
                plans[plan_file.name] = plan_file.read_text(encoding="utf-8")
            except Exception:
                pass

    return plans


# ── Commands ──────────────────────────────────────────────────────────────


def cmd_setup(machine_name=None):
    """Create a new sync gist and register this machine."""
    if machine_name is None:
        machine_name = socket.gethostname().lower().replace(" ", "-")

    config = get_config()
    if config and "gist_id" in config:
        print(f"Already configured.")
        print(f"  Gist ID:      {config['gist_id']}")
        print(f"  Machine name: {config.get('machine_name', '?')}")
        print("\nTo reconfigure, delete ~/.claude/sync-config.json")
        return

    now = datetime.now(timezone.utc).isoformat()
    manifest = {
        "machines": {
            machine_name: {
                "hostname": socket.gethostname(),
                "first_seen": now,
                "last_sync": None,
                "projects": [],
            }
        }
    }

    gist_data = {
        "description": "Claude Code Sync",
        "public": False,
        "files": {"manifest.json": {"content": json.dumps(manifest, indent=2)}},
    }

    result = gh_api("gists", "POST", gist_data)
    gist_id = result["id"]

    save_config({"gist_id": gist_id, "machine_name": machine_name})

    print(f"Sync created successfully!")
    print(f"  Gist ID:      {gist_id}")
    print(f"  Machine name: {machine_name}")
    print(f"\nTo connect another machine, run:")
    print(f"  python sync.py setup-join {gist_id} <machine-name>")


def cmd_setup_join(gist_id, machine_name=None):
    """Join an existing sync gist."""
    if machine_name is None:
        machine_name = socket.gethostname().lower().replace(" ", "-")

    # Verify gist exists and is accessible
    try:
        result = gh_api(f"gists/{gist_id}")
    except RuntimeError as e:
        print(f"Error: Could not access gist {gist_id}")
        print(f"  {e}")
        return

    if not result:
        print(f"Error: Gist {gist_id} not found")
        return

    # Save config locally
    save_config({"gist_id": gist_id, "machine_name": machine_name})

    # Add this machine to the manifest
    manifest_content = (
        result.get("files", {}).get("manifest.json", {}).get("content", "{}")
    )
    manifest = json.loads(manifest_content)

    if "machines" not in manifest:
        manifest["machines"] = {}

    now = datetime.now(timezone.utc).isoformat()
    manifest["machines"][machine_name] = {
        "hostname": socket.gethostname(),
        "first_seen": now,
        "last_sync": None,
        "projects": [],
    }

    update_data = {
        "files": {"manifest.json": {"content": json.dumps(manifest, indent=2)}}
    }
    gh_api(f"gists/{gist_id}", "PATCH", update_data)

    print(f"Joined sync successfully!")
    print(f"  Gist ID:      {gist_id}")
    print(f"  Machine name: {machine_name}")

    # Show other machines
    others = [n for n in manifest["machines"] if n != machine_name]
    if others:
        print(f"  Other machines: {', '.join(others)}")


def cmd_push():
    """Push local memory state to the shared gist."""
    config = get_config()
    if not config:
        print("Not configured. Run: python sync.py setup")
        return

    gist_id = config["gist_id"]
    machine_name = config["machine_name"]

    projects = gather_memory()
    plans = gather_plans()
    now = datetime.now(timezone.utc).isoformat()

    machine_data = {
        "machine": machine_name,
        "hostname": socket.gethostname(),
        "synced_at": now,
        "projects": projects,
        "plans": plans,
    }

    # Fetch current gist to update manifest
    gist = gh_api(f"gists/{gist_id}")
    manifest_content = (
        gist.get("files", {}).get("manifest.json", {}).get("content", "{}")
    )
    manifest = json.loads(manifest_content)

    if "machines" not in manifest:
        manifest["machines"] = {}

    manifest["machines"][machine_name] = {
        "hostname": socket.gethostname(),
        "last_sync": now,
        "projects": list(projects.keys()),
    }

    # Push both manifest and machine data
    update_data = {
        "files": {
            "manifest.json": {"content": json.dumps(manifest, indent=2)},
            f"{machine_name}.json": {
                "content": json.dumps(machine_data, indent=2)
            },
        }
    }

    gh_api(f"gists/{gist_id}", "PATCH", update_data)

    print(f"Pushed from '{machine_name}':")

    # Report memory files
    total_files = 0
    for proj_name, proj_data in projects.items():
        mem_count = len(proj_data.get("memory", {}))
        total_files += mem_count
        files_list = ", ".join(proj_data.get("memory", {}).keys())
        print(f"  {proj_name}: {mem_count} memory file(s) ({files_list})")

    if not projects:
        print("  (no memory files found)")

    # Report plans
    if plans:
        print(f"  Plans: {len(plans)} file(s) ({', '.join(plans.keys())})")
        total_files += len(plans)

    print(f"\nTotal: {len(projects)} project(s), {total_files} file(s)")
    print(f"Synced at: {now}")


def cmd_pull(merge=False):
    """Pull remote state and optionally merge into local memory."""
    config = get_config()
    if not config:
        print("Not configured. Run: python sync.py setup")
        return

    gist_id = config["gist_id"]
    machine_name = config["machine_name"]

    gist = gh_api(f"gists/{gist_id}")

    # Collect data from other machines
    other_machines = {}
    for fname, fdata in gist.get("files", {}).items():
        if fname == "manifest.json":
            continue
        if fname.endswith(".json"):
            name = fname[:-5]
            if name != machine_name:
                try:
                    other_machines[name] = json.loads(fdata.get("content", "{}"))
                except json.JSONDecodeError:
                    pass

    if not other_machines:
        print("No other machines found in sync.")
        return

    print("=== Updates from other machines ===\n")

    changes_available = 0

    for name, data in other_machines.items():
        print(f"Machine: {name} ({data.get('hostname', '?')})")
        print(f"Last sync: {data.get('synced_at', 'never')}")

        # Show memory files
        for proj_name, proj_data in data.get("projects", {}).items():
            print(f"\n  Project: {proj_name}")
            memory = proj_data.get("memory", {})

            for mem_file, content in memory.items():
                local_dir = PROJECTS_DIR / proj_name / "memory"
                local_path = local_dir / mem_file

                if local_path.exists():
                    local_content = local_path.read_text(encoding="utf-8")
                    if local_content == content:
                        print(f"    {mem_file}: identical")
                    else:
                        print(f"    {mem_file}: DIFFERS from local")
                        changes_available += 1
                        if merge:
                            local_path.write_text(content, encoding="utf-8")
                            print(f"      -> Merged remote version")
                else:
                    print(f"    {mem_file}: NEW (not in local)")
                    changes_available += 1
                    if merge:
                        local_dir.mkdir(parents=True, exist_ok=True)
                        local_path.write_text(content, encoding="utf-8")
                        print(f"      -> Written to local")

        # Show plans
        remote_plans = data.get("plans", {})
        if remote_plans:
            print(f"\n  Plans:")
            for plan_name, content in remote_plans.items():
                local_path = PLANS_DIR / plan_name
                if local_path.exists():
                    local_content = local_path.read_text(encoding="utf-8")
                    if local_content == content:
                        print(f"    {plan_name}: identical")
                    else:
                        print(f"    {plan_name}: DIFFERS from local")
                        changes_available += 1
                        if merge:
                            local_path.write_text(content, encoding="utf-8")
                            print(f"      -> Merged remote version")
                else:
                    print(f"    {plan_name}: NEW (not in local)")
                    changes_available += 1
                    if merge:
                        PLANS_DIR.mkdir(parents=True, exist_ok=True)
                        local_path.write_text(content, encoding="utf-8")
                        print(f"      -> Written to local")

        print()

    if merge:
        print(f"Merged {changes_available} changed file(s) from remote machines.")
    elif changes_available > 0:
        print(
            f"{changes_available} file(s) differ. Run with --merge to apply remote changes."
        )
    else:
        print("Everything is in sync!")


def cmd_status():
    """Show overview of all synced machines."""
    config = get_config()
    if not config:
        print("Not configured. Run: python sync.py setup")
        return

    gist_id = config["gist_id"]
    machine_name = config["machine_name"]

    gist = gh_api(f"gists/{gist_id}")
    manifest_content = (
        gist.get("files", {}).get("manifest.json", {}).get("content", "{}")
    )
    manifest = json.loads(manifest_content)

    print("=== Claude Code Sync Status ===")
    print(f"Gist ID: {gist_id}")
    print(f"This machine: {machine_name}\n")

    machines = manifest.get("machines", {})
    if not machines:
        print("No machines registered.")
        return

    for name, info in machines.items():
        marker = " <- you" if name == machine_name else ""
        print(f"  {name}{marker}")
        print(f"    Hostname:  {info.get('hostname', '?')}")
        last_sync = info.get("last_sync")
        if last_sync:
            # Show relative time
            try:
                sync_dt = datetime.fromisoformat(last_sync)
                now = datetime.now(timezone.utc)
                delta = now - sync_dt
                if delta.days > 0:
                    ago = f"{delta.days}d ago"
                elif delta.seconds > 3600:
                    ago = f"{delta.seconds // 3600}h ago"
                elif delta.seconds > 60:
                    ago = f"{delta.seconds // 60}m ago"
                else:
                    ago = "just now"
                print(f"    Last sync: {ago} ({last_sync})")
            except Exception:
                print(f"    Last sync: {last_sync}")
        else:
            print(f"    Last sync: never")

        projects = info.get("projects", [])
        if projects:
            print(f"    Projects:  {', '.join(projects)}")
        print()


# ── Main ──────────────────────────────────────────────────────────────────


def main():
    if len(sys.argv) < 2:
        print("Claude Code Sync")
        print()
        print("Commands:")
        print("  setup [name]              Create a new sync (first machine)")
        print("  setup-join <gist-id> [name]  Join an existing sync")
        print("  push                      Upload local memory to gist")
        print("  pull [--merge]            Download and optionally merge remote memory")
        print("  status                    Show all synced machines")
        sys.exit(0)

    command = sys.argv[1]

    if command == "setup":
        name = sys.argv[2] if len(sys.argv) > 2 else None
        cmd_setup(name)
    elif command == "setup-join":
        if len(sys.argv) < 3:
            print("Usage: sync.py setup-join <gist-id> [machine-name]")
            sys.exit(1)
        gist_id = sys.argv[2]
        name = sys.argv[3] if len(sys.argv) > 3 else None
        cmd_setup_join(gist_id, name)
    elif command == "push":
        cmd_push()
    elif command == "pull":
        merge = "--merge" in sys.argv
        cmd_pull(merge=merge)
    elif command == "status":
        cmd_status()
    else:
        print(f"Unknown command: {command}")
        print("Run without arguments to see usage.")
        sys.exit(1)


if __name__ == "__main__":
    main()
