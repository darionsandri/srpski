#!/usr/bin/env python3
"""Runs one 'Curate video lessons' job end to end. Portable: the same steps work on
GitHub's Linux runners and on a self-hosted Windows runner (home connection, which
YouTube doesn't block for captions).

Reads the workflow inputs from env (TOPICS, PER_TOPIC, VIDEO_URL, REMOVE_VIDEO, RETRY),
checks out the `content` branch into ./site, runs curate.py, and pushes any changes.
Needs GITHUB_TOKEN and GITHUB_REPOSITORY (provided by Actions).
"""
from __future__ import annotations
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = Path("site")


def git(*args: str, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, check=check, text=True, capture_output=True)


def _force_remove(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)  # Windows marks git objects read-only
    func(path)


def checkout_site(remote: str) -> None:
    if SITE.exists():
        shutil.rmtree(SITE, onerror=_force_remove)  # self-hosted workspaces persist between runs
    if git("ls-remote", "--exit-code", "--heads", remote, "content", check=False).returncode == 0:
        git("clone", "--depth", "1", "--branch", "content", remote, str(SITE))
    else:
        SITE.mkdir()
        git("init", "-b", "content", cwd=SITE)
        git("remote", "add", "origin", remote, cwd=SITE)


def curate_args() -> list[str]:
    topics = os.environ.get("TOPICS") or "sport,food,music,travel,film,tech"
    if os.environ.get("REMOVE_VIDEO"):
        return ["--remove", os.environ["REMOVE_VIDEO"]]
    if os.environ.get("VIDEO_URL"):
        return ["--video", os.environ["VIDEO_URL"], "--topics", topics.split(",")[0].strip()]
    args = ["--topics", topics, "--per-topic", os.environ.get("PER_TOPIC") or "3"]
    if (os.environ.get("RETRY") or "").lower() == "true":
        args.append("--retry-skipped")
    return args


def publish() -> None:
    git("config", "user.name", "srpski-curator", cwd=SITE)
    git("config", "user.email", "actions@users.noreply.github.com", cwd=SITE)
    git("add", "-A", cwd=SITE)
    if git("diff", "--cached", "--quiet", cwd=SITE, check=False).returncode == 0:
        print("Nothing new to publish")
        return
    git("commit", "-m", "Curated video lessons", cwd=SITE)
    git("push", "origin", "content", cwd=SITE)
    print("Published to the content branch")


def main() -> int:
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("GITHUB_TOKEN and GITHUB_REPOSITORY are required"); return 2
    checkout_site(f"https://x-access-token:{token}@github.com/{repo}.git")
    code = subprocess.run([sys.executable, str(HERE / "curate.py"), "--site", str(SITE), *curate_args()]).returncode
    if code in (0, 3):  # 3 = stopped early (billing / rate limit): still save progress, then report failure
        publish()
    return code


if __name__ == "__main__":
    sys.exit(main())
