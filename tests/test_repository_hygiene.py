import hashlib
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def tracked_files():
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    )
    return [ROOT / line for line in result.stdout.splitlines()]


def iter_tracked_text_files():
    for path in tracked_files():
        if path.name == "test_repository_hygiene.py":
            continue
        if path.suffix.lower() in {".py", ".md", ".txt", ".example", ""}:
            yield path


def test_required_handoff_docs_exist():
    required = [
        "README.md",
        "docs/DOCUMENTATION_ROADMAP.md",
        "docs/PROJECT_COMPLETION_CHECKLIST.md",
        "docs/SECURITY_AND_SHARING_CHECKLIST.md",
        "docs/REPRODUCIBILITY.md",
        "docs/DATA_INVENTORY.md",
        "docs/CANONICAL_WORKFLOWS.md",
        "docs/RESEARCH_STORY.md",
        "docs/FIGURE_INDEX.md",
        "docs/FUTURE_WORK.md",
        ".env.example",
        ".gitignore",
        "requirements.txt",
    ]
    missing = [path for path in required if not (ROOT / path).exists()]
    assert not missing


def test_no_tracked_python_caches_or_runtime_logs():
    blocked = []
    for path in tracked_files():
        if path.is_file() and ("__pycache__" in path.parts or path.suffix == ".pyc" or path.name == "agent.log"):
            blocked.append(path.relative_to(ROOT).as_posix())
    assert blocked == []


# Salted SHA-256 digests of credentials and host details that appeared in early
# commits. Only digests are kept here, so this test no longer republishes the
# values it guards against. The values themselves must still be rotated.
CREDENTIAL_SALT = "oil-pump-hygiene-v1"
BLOCKED_DIGESTS = {
    "87e9d71202163a5db4c712f1285e9a8d6c069ed1c5f3b7824323983b566fb3fd",
    "21e600caef7c3749e353190dcf05b1bdbe8671bc84f1dabd03a19007e173f231",
    "6393eb30aebd6cce4a72e4ef37a93fb85ec5e60ea910221cead89c0f664b1591",
    "7506fffe2525572c3e677fe9256cb6ee17c70de889fa6620bd2806d243596dad",
}
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_.!@#$%^&*+\-]+")


def _digest(token):
    return hashlib.sha256((CREDENTIAL_SALT + token).encode()).hexdigest()


def _candidate_tokens(text):
    # Whole tokens, plus each token with common trailing punctuation trimmed,
    # so a value is caught whether or not it is followed by "." or ",".
    for token in TOKEN_PATTERN.findall(text):
        yield token
        trimmed = token.rstrip(".,;")
        if trimmed != token:
            yield trimmed
        for part in re.split(r"[@:]", token):
            if part and part != token:
                yield part


def test_known_private_credentials_are_not_in_tracked_text_files():
    findings = []
    for path in iter_tracked_text_files():
        text = path.read_text(errors="ignore")
        hits = {_digest(t) for t in _candidate_tokens(text)} & BLOCKED_DIGESTS
        if hits:
            findings.append(f"{path.relative_to(ROOT)} contains {len(hits)} blocked value(s)")
    assert findings == []


def test_digest_check_catches_a_planted_value():
    planted = "sentinel-value-for-hygiene-test"
    assert _digest(planted) not in BLOCKED_DIGESTS
    digests = BLOCKED_DIGESTS | {_digest(planted)}
    text = f'password = "{planted}",'
    assert {_digest(t) for t in _candidate_tokens(text)} & digests
