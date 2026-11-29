#!/usr/bin/env python3
"""GitHub REST API Pusher for environments where git over TCP port 443 is blocked.

Uses api.github.com to push files directly using the Git Database API.
"""

import os
import sys
import base64
import subprocess
from pathlib import Path
from typing import List, Set, Dict, Any
import httpx

def get_gh_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        res = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        if res.returncode == 0:
            token = res.stdout.strip()
    if not token:
        raise RuntimeError("No GitHub token found. Please set GITHUB_TOKEN or run 'gh auth login'.")
    return token

def is_text_file(data: bytes) -> bool:
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False

def push_directory_to_github(
    local_dir: Path,
    repo_name: str,
    commit_message: str,
    ignore_prefixes: Set[str] = None
):
    ignore_prefixes = ignore_prefixes or set()
    token = get_gh_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Git-API-Pusher/1.0"
    }
    client = httpx.Client(base_url="https://api.github.com", headers=headers, timeout=60.0)

    print(f"\n🚀 Scanning files in {local_dir} for {repo_name}...")
    files_to_push = []
    for p in local_dir.rglob("*"):
        if not p.is_file():
            continue
        rel_str = str(p.relative_to(local_dir))
        
        # Check ignore patterns
        parts = Path(rel_str).parts
        if any(part.startswith(".") and part not in {".gitignore", ".dockerignore", ".env.example"} for part in parts):
            continue
        if any(part in {"__pycache__", ".pytest_cache", ".venv", "venv", ".git", "node_modules"} for part in parts):
            continue
        if any(rel_str.startswith(pref) for pref in ignore_prefixes):
            continue
        if rel_str.endswith((".pyc", ".log", ".bak-*", ".patch-backup")):
            continue
        if "bak-" in rel_str:
            continue

        files_to_push.append((p, rel_str))

    print(f"📦 Total files to upload: {len(files_to_push)}")

    # Ensure repository is initialized with at least one commit
    res_ref = client.get(f"/repos/{repo_name}/git/ref/heads/main")
    if res_ref.status_code in {404, 409}:
        print("🌱 Initializing empty repository via Contents API...")
        # Find README.md or use the first file
        init_file = local_dir / "README.md"
        if not init_file.is_file():
            init_file = files_to_push[0][0]
        init_rel = str(init_file.relative_to(local_dir))
        init_content_b64 = base64.b64encode(init_file.read_bytes()).decode("ascii")
        res_init = client.put(
            f"/repos/{repo_name}/contents/{init_rel}",
            json={
                "message": "Initial commit",
                "content": init_content_b64,
                "branch": "main"
            }
        )
        if res_init.status_code not in {200, 201}:
            raise RuntimeError(f"Failed to initialize repository: {res_init.status_code} {res_init.text}")
        print("  Repository initialized with root commit.")

    # 1. Upload Blobs
    tree_items = []
    for idx, (abs_path, rel_path) in enumerate(files_to_push, 1):
        content_bytes = abs_path.read_bytes()
        if is_text_file(content_bytes):
            payload = {
                "content": content_bytes.decode("utf-8"),
                "encoding": "utf-8"
            }
        else:
            payload = {
                "content": base64.b64encode(content_bytes).decode("ascii"),
                "encoding": "base64"
            }

        res = client.post(f"/repos/{repo_name}/git/blobs", json=payload)
        if res.status_code != 201:
            raise RuntimeError(f"Failed to create blob for {rel_path}: {res.status_code} {res.text}")
        blob_sha = res.json()["sha"]

        mode = "100755" if os.access(abs_path, os.X_OK) and not abs_path.name.endswith((".md", ".txt", ".json", ".html", ".png", ".jpg", ".webp", ".svg")) else "100644"
        tree_items.append({
            "path": rel_path,
            "mode": mode,
            "type": "blob",
            "sha": blob_sha
        })
        if idx % 10 == 0 or idx == len(files_to_push):
            print(f"  [{idx:02d}/{len(files_to_push)}] Uploaded blobs...")

    # 2. Create Tree
    print("🌲 Creating Git tree on GitHub...")
    res_tree = client.post(f"/repos/{repo_name}/git/trees", json={"tree": tree_items})
    if res_tree.status_code != 201:
        raise RuntimeError(f"Failed to create tree: {res_tree.status_code} {res_tree.text}")
    tree_sha = res_tree.json()["sha"]
    print(f"  Tree SHA: {tree_sha}")

    # 3. Check for existing commit (parents)
    parent_commits = []
    res_ref = client.get(f"/repos/{repo_name}/git/ref/heads/main")
    if res_ref.status_code == 200:
        parent_sha = res_ref.json()["object"]["sha"]
        parent_commits.append(parent_sha)
        print(f"  Parent commit: {parent_sha}")

    # 4. Create Commit
    print("✍️  Creating Git commit...")
    commit_payload = {
        "message": commit_message,
        "tree": tree_sha,
        "parents": parent_commits
    }
    res_commit = client.post(f"/repos/{repo_name}/git/commits", json=commit_payload)
    if res_commit.status_code != 201:
        raise RuntimeError(f"Failed to create commit: {res_commit.status_code} {res_commit.text}")
    commit_sha = res_commit.json()["sha"]
    print(f"  Commit SHA: {commit_sha}")

    # 5. Update or Create Ref
    print("🔗 Updating branch 'main'...")
    if parent_commits:
        res_update = client.patch(f"/repos/{repo_name}/git/refs/heads/main", json={"sha": commit_sha, "force": True})
    else:
        res_update = client.post(f"/repos/{repo_name}/git/refs", json={"ref": "refs/heads/main", "sha": commit_sha})

    if res_update.status_code not in {200, 201}:
        raise RuntimeError(f"Failed to update ref: {res_update.status_code} {res_update.text}")

    print(f"✅ Successfully pushed {repo_name} to main!")
    print(f"🌐 Repository URL: https://github.com/{repo_name}\n")

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "all"

    if target in {"backend", "all"}:
        cv_bot_dir = Path(__file__).resolve().parent.parent
        push_directory_to_github(
            local_dir=cv_bot_dir,
            repo_name="HAROUNTOUM/alim-cv-bot",
            commit_message="feat: initial commit for alim-cv-bot RAG backend",
            ignore_prefixes={".venv", ".git", "eval", ".pytest_cache"}
        )

    if target in {"frontend", "all"}:
        portfolio_dir = Path(__file__).resolve().parent.parent.parent
        push_directory_to_github(
            local_dir=portfolio_dir,
            repo_name="HAROUNTOUM/portfolio",
            commit_message="feat: initial commit for Abdelalim Toum portfolio (Vercel ready)",
            ignore_prefixes={"cv-bot", ".patch-backup", ".claude", "server.py", "haystack_pipeline.py"}
        )
