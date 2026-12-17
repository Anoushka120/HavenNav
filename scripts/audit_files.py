"""Offline Git file hygiene check. Report locations only, never matched values."""

import re
import subprocess
from pathlib import Path

patterns = {
    "credential assignment": r"""(?i)(?:password|api[_-]?key|access[_-]?token|secret)\s*[:=]\s*['"][^'"]{12,}['"]""",
    "provider key": r"(?:gh[pousr]_[A-Za-z0-9]{28,}|github_pat_[A-Za-z0-9_]{30,}|(?:AKIA|ASIA)[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{25,})",
    "auth material": r"(?:-----BEGIN [A-Z ]*PRIVATE KEY|Bearer [a-zA-Z0-9._-]{20,}|://[^/\s:@]+:[^/\s@]+@|eyJ[\w-]+\.[\w-]+\.[\w-]+)",
}


def scan():
    paths = (
        subprocess.check_output(
            [
                "git",
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
                "--",
                "backend",
                "frontend",
                "scripts",
                "tests",
                "evaluation",
                "docs",
                "README.md",
                ".env.example",
                ".gitignore",
            ]
        )
        .decode()
        .strip("\0")
        .split("\0")
    )
    findings = []
    for name in paths:
        data = Path(name).read_bytes()
        if data.startswith(b"SQLite format") or re.search(
            r"(^|/)(?:\.env(?!\.example$).*|.*\.(?:db|sqlite3?|pem|pfx|key))$", name
        ):
            findings.append((name, "private file"))
        for kind, pat in patterns.items():
            if any(
                re.search(pat, line) and "secrets.token_urlsafe(" not in line
                for line in data.decode("utf8", errors="replace").splitlines()
            ):
                findings.append((name, kind))
    print(
        f"{len(paths)} source and artifact files inspected; review candidates: {findings}"
    )
    return findings


if __name__ == "__main__":
    raise SystemExit(bool(scan()))
