"""Main daily cloud orchestrator: Google Doc -> Gemini API -> GitHub Public Repos."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Set
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.gdocs_parser import fetch_google_doc_markdown, parse_latest_ideas

TRACKER_PATH = Path("published_ideas.json")


def load_tracker() -> Dict[str, Any]:
    if TRACKER_PATH.exists():
        return json.loads(TRACKER_PATH.read_text(encoding="utf-8"))
    return {"doc_id": "", "last_checked_update": "", "published": []}


def save_tracker(data: Dict[str, Any]) -> None:
    TRACKER_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _list_repos_via_rest_api(owner: str, use_token: bool = True) -> Set[str]:
    repos: Set[str] = set()
    token = os.environ.get("GH_TOKEN", "").strip() if use_token else ""
    headers = {
        "User-Agent": "gdocs-to-github-cloud-bot/1.1",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    for page in range(1, 11):
        url = f"https://api.github.com/users/{owner}/repos?per_page=100&page={page}"
        req = Request(url, headers=headers)
        with urlopen(req, timeout=30) as resp:
            items = json.loads(resp.read().decode("utf-8") or "[]")
        if not items:
            break
        for item in items:
            if isinstance(item, dict) and item.get("name"):
                repos.add(str(item["name"]).lower())
        if len(items) < 100:
            break
    return repos


def list_existing_github_repos(owner: str, retries: int = 3) -> Set[str]:
    """List existing repos via `gh` CLI with stderr diagnostics and REST API fallback."""
    last_err = ""
    for attempt in range(1, max(1, retries) + 1):
        try:
            proc = subprocess.run(
                ["gh", "repo", "list", owner, "--limit", "300", "--json", "name"],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0:
                items = json.loads(proc.stdout or "[]")
                return {item["name"].lower() for item in items}
            last_err = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()
            print(f"[WARN] gh repo list attempt {attempt}/{retries} failed: {last_err}")
        except (OSError, json.JSONDecodeError) as exc:
            last_err = str(exc)
            print(f"[WARN] gh repo list attempt {attempt}/{retries} raised: {exc}")
        if attempt < retries:
            time.sleep(2.0 * attempt)

    print(
        f"[WARN] Falling back to GitHub REST API after gh repo list failures ({last_err}). "
        "Verify GH_PAT secret is valid and not expired if repo creation fails."
    )
    try:
        return _list_repos_via_rest_api(owner, use_token=True)
    except HTTPError as exc:
        if exc.code == 401:
            print(
                "[WARN] GH_TOKEN returned HTTP 401 (invalid or expired GH_PAT). "
                "Retrying unauthenticated public repo listing."
            )
            return _list_repos_via_rest_api(owner, use_token=False)
        raise
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Failed to list repos for {owner} via gh CLI and REST API: {exc}") from exc


def sanitize_repo_name(name: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")
    return slug[:50] or "daily-idea-repo"


def write_repo_files(repo_dir: Path, files: List[Dict[str, str]]) -> None:
    for f in files:
        rel = Path(f["path"])
        if rel.is_absolute() or ".." in rel.parts:
            continue
        target = repo_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f["content"], encoding="utf-8")


def publish_repo(owner: str, repo_name: str, description: str, files: List[Dict[str, str]]) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        repo_dir = Path(tmp) / repo_name
        repo_dir.mkdir(parents=True, exist_ok=True)
        write_repo_files(repo_dir, files)

        # Run unit tests if present (non-fatal warning if none)
        if (repo_dir / "tests").exists():
            test_proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                cwd=repo_dir,
                capture_output=True,
                text=True,
            )
            print(test_proc.stdout)
            if test_proc.returncode != 0:
                print(test_proc.stderr)
                raise RuntimeError(f"Unit tests failed for generated repo {repo_name}")

        subprocess.run(["git", "init", "-b", "main"], cwd=repo_dir, check=True)
        subprocess.run(["git", "config", "user.name", "Muhammad Naza Firmansyah"], cwd=repo_dir, check=True)
        subprocess.run(
            ["git", "config", "user.email", "190960433+nazaa-arch@users.noreply.github.com"],
            cwd=repo_dir,
            check=True,
        )
        subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", f"Initial commit: {repo_name}"], cwd=repo_dir, check=True)

        create_proc = subprocess.run(
            [
                "gh",
                "repo",
                "create",
                f"{owner}/{repo_name}",
                "--public",
                "--source=.",
                "--remote=origin",
                "--push",
                "--description",
                description[:200],
            ],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if create_proc.stdout.strip():
            print(create_proc.stdout.strip())
        if create_proc.returncode != 0:
            err_msg = (create_proc.stderr or create_proc.stdout or f"exit {create_proc.returncode}").strip()
            print(f"[ERROR] gh repo create failed for {owner}/{repo_name}: {err_msg}", file=sys.stderr)
            raise RuntimeError(f"gh repo create failed: {err_msg}")
        return f"https://github.com/{owner}/{repo_name}"


def main() -> int:
    doc_id = os.environ.get("GOOGLE_DOC_ID", "1Mg7pZ6mxJUeQF5dxGQZv52dW2Adpb_ovn9rGIC15ppQ")
    owner = os.environ.get("GITHUB_OWNER", "nazaa-arch")
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"

    print(f"Fetching Google Doc: {doc_id}")
    md_text = fetch_google_doc_markdown(doc_id)
    update_date, ideas = parse_latest_ideas(md_text)
    print(f"Latest update: {update_date} ({len(ideas)} ideas found)")

    tracker = load_tracker()
    tracker["doc_id"] = doc_id
    tracker["last_checked_update"] = update_date
    published_titles = {item["idea_title"].strip().lower() for item in tracker.get("published", [])}

    existing_repos = list_existing_github_repos(owner) if not dry_run else set()

    new_count = 0
    for idea in ideas:
        if idea.title.strip().lower() in published_titles:
            print(f"[SKIP] Already published: {idea.title}")
            continue

        print(f"[NEW] Generating repo for: {idea.title}")
        if dry_run:
            print(f"  [DRY RUN] Would generate and publish repo for: {idea.title}")
            continue

        from src.generator import generate_repository_spec

        spec = generate_repository_spec(idea.title, idea.context, existing_repos)
        repo_name = sanitize_repo_name(spec["repo_name"])
        if repo_name in existing_repos:
            repo_name = f"{repo_name}-v2"

        url = publish_repo(owner, repo_name, spec["description"], spec["files"])
        existing_repos.add(repo_name)
        published_titles.add(idea.title.strip().lower())
        tracker.setdefault("published", []).append(
            {
                "update_date": update_date,
                "idea_title": idea.title,
                "repo_name": repo_name,
                "url": url,
            }
        )
        save_tracker(tracker)
        new_count += 1
        print(f"[PUBLISHED] {url}")

    print(f"Done. Published {new_count} new repositories.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
