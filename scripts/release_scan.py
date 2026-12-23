"""Conservative local privacy/credential pattern checks; never print matches.

Not a comprehensive secret scanner. Non-noreply Git identities are release
blockers until reviewed by the owner. No history rewriting or GitHub writes.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path


PATTERNS = {
    "email-like string": re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "credential-like string": re.compile(rb"(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"),
    "personal home path": re.compile(rb"(?:[A-Za-z]:[\\/]+Users[\\/]+[A-Za-z0-9_-]+|/home/[a-z0-9_-]+/|/mnt/c/Users/[A-Za-z0-9_-]+)", re.I),
}


def git(*args) -> bytes:
    return subprocess.check_output(["git", *args])


def issues(data: bytes) -> list[str]:
    return [label for label, pattern in PATTERNS.items() if pattern.search(data)]


def main() -> int:
    root = Path(git("rev-parse", "--show-toplevel").decode("utf-8").strip())
    candidates = set(git("ls-files", "-co", "--exclude-standard", "-z").decode("utf-8").split("\0")) - {""}
    findings = 0
    for filename in sorted(candidates):
        path = root / filename
        if path.is_file():
            labels = issues(path.read_bytes())
            if labels:
                findings += 1
                print(f"WORKTREE {filename}: {', '.join(labels)}")
    seen = set()
    for row in git("rev-list", "--objects", "--all").decode("utf-8").splitlines():
        oid, _, filename = row.partition(" ")
        if oid in seen or not filename:
            continue
        seen.add(oid)
        if git("cat-file", "-t", oid).strip() != b"blob":
            continue
        labels = issues(git("cat-file", "blob", oid))
        if labels:
            findings += 1
            print(f"HISTORY {oid[:8]}: {', '.join(labels)}")
    commits = git("log", "--all", "--format=%H%x00%ae%x00%ce").decode("utf-8").splitlines()
    for line in commits:
        sha, author, committer = line.split("\0")
        for role, address in (("author", author), ("committer", committer)):
            if not re.fullmatch(r"[^@]+@users\.noreply\.github\.com|noreply@github\.com", address, re.I):
                findings += 1
                print(f"HISTORY {sha[:8]}: {role} identity requires owner review (address hidden)")
    print(f"Scanned {len(candidates)} candidate paths, {len(seen)} historical object paths, {len(commits)} commits. Findings: {findings}")
    return int(findings != 0)


if __name__ == "__main__":
    raise SystemExit(main())
