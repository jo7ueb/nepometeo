"""Fail closed on tracked data paths until the public gate is implemented."""
import subprocess
import sys


def forbidden(path: str) -> bool:
    if path.startswith(("raw/", "data/anonymized/")):
        return True
    if path.startswith(("data/published/", "reports/")):
        return path not in {"data/published/.gitkeep", "reports/.gitkeep"}
    return False


def main() -> int:
    files = subprocess.check_output(["git", "ls-files", "-z"]).decode(
        "utf-8", errors="surrogateescape"
    )
    count = sum(forbidden(path) for path in files.split("\0") if path)
    if count:
        print(f"Data guard failed: {count} prohibited tracked path(s).", file=sys.stderr)
        return 1
    print("Data guard passed (path check only; not a content or history audit).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
