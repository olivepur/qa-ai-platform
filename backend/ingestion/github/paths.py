"""Selective path rules for test-automation repository indexing."""

import re
from pathlib import PurePosixPath

# Only these paths are ingested (POSIX-style, repo-relative)
ALLOWED_PATH_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"^features/.+\.feature$", re.IGNORECASE),
    re.compile(r"^step-definitions/.+\.(js|ts)$", re.IGNORECASE),
    re.compile(r"^support/.+\.(js|ts)$", re.IGNORECASE),
]

EXCLUDED_DIR_NAMES = frozenset(
    {
        "node_modules",
        "dist",
        "build",
        "screenshots",
        "videos",
        "reports",
        "coverage",
        ".git",
        ".next",
        "cypress",
        "downloads",
        "fixtures",
    }
)

EXCLUDED_FILE_NAMES = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        ".DS_Store",
    }
)

EXCLUDED_EXTENSIONS = frozenset(
    {".png", ".jpg", ".jpeg", ".gif", ".mp4", ".webm", ".pdf", ".zip", ".log"}
)


def normalize_repo_path(path: str) -> str:
    return PurePosixPath(path.replace("\\", "/")).as_posix().lstrip("./")


def is_excluded_path(path: str) -> bool:
    normalized = normalize_repo_path(path)
    parts = PurePosixPath(normalized).parts
    if any(part in EXCLUDED_DIR_NAMES for part in parts):
        return True
    name = PurePosixPath(normalized).name
    if name in EXCLUDED_FILE_NAMES:
        return True
    suffix = PurePosixPath(normalized).suffix.lower()
    if suffix in EXCLUDED_EXTENSIONS:
        return True
    return False


def is_allowed_automation_path(path: str) -> bool:
    normalized = normalize_repo_path(path)
    if is_excluded_path(normalized):
        return False
    return any(p.match(normalized) for p in ALLOWED_PATH_PATTERNS)


def classify_automation_path(path: str) -> str | None:
    """Return asset type: feature_file | step_definition | support_util | None."""
    normalized = normalize_repo_path(path)
    if not is_allowed_automation_path(normalized):
        return None
    lower = normalized.lower()
    if lower.endswith(".feature"):
        return "feature_file"
    if "/step-definitions/" in lower or lower.startswith("step-definitions/"):
        return "step_definition"
    if "/support/" in lower or lower.startswith("support/"):
        return "support_util"
    return None
