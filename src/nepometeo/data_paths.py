"""Common runtime-data layout; no data is collected by this module."""
import os
from dataclasses import dataclass
from pathlib import Path

ENV_DATA_ROOT = "NEPOMETEO_DATA_ROOT"
LAYOUT = (
    "private/raw",
    "private/normalized",
    "private/ledger",
    "private/assessments",
    "private/metrics",
    "publication/datasets",
    "publication/reports",
)


@dataclass(frozen=True)
class DataPaths:
    root: Path

    @classmethod
    def resolve(
        cls,
        repository_root: Path,
        *,
        override: str | Path | None = None,
        configured: str | Path | None = None,
    ) -> "DataPaths":
        """Explicit override > environment > local configuration > default.

        Relative paths are relative to repository_root, not the current directory.
        In-checkout data may only use the ignored data/ root.
        External roots must be in a non-Git location selected by the operator.
        """
        repo = repository_root.resolve()
        candidate = override
        if candidate is None:
            candidate = os.environ.get(ENV_DATA_ROOT) or configured or "data"
        if not str(candidate).strip():
            raise ValueError("empty data root")
        root = Path(candidate).expanduser()
        if not root.is_absolute():
            root = repo / root
        root = root.resolve()
        if root == repo or root in repo.parents:
            raise ValueError("data root overlaps repository")
        if root.is_relative_to(repo) and root != repo / "data":
            raise ValueError("in-repository data root must be data/")
        # Reject a root in any Git worktree (except this checkout's ignored data/).
        if root != repo / "data" and any(
            (path / ".git").exists() for path in (root, *root.parents)
        ):
            raise ValueError("external data root must not be in a Git worktree")
        return cls(root)

    def directory(self, name: str) -> Path:
        if name not in LAYOUT:
            raise ValueError("unknown data directory")
        path = self.root / name
        if path.resolve() != path:
            raise ValueError("data layout must not traverse a symbolic link")
        return path

    def initialize(self) -> None:
        # Validate all destinations before creating any of them.
        paths = [self.directory(name) for name in LAYOUT]
        for path in paths:
            path.mkdir(parents=True, exist_ok=True)
