"""Fail closed on tracked data paths until the public gate is implemented."""
import subprocess
import sys

PLACEHOLDERS = {"data/published/.gitkeep", "reports/.gitkeep"}
DATA_ROOTS = ("raw", "data/anonymized", "data/published", "reports")


def forbidden(path: str) -> bool:
    if path in PLACEHOLDERS:
        return False
    return any(path == root or path.startswith(root + "/") for root in DATA_ROOTS)


def main() -> int:
    files = subprocess.check_output(["git", "ls-files", "-z"]).decode(
        "utf-8", errors="surrogateescape"
    )
    count = 0
    for path in filter(None, files.split("\0")):
        if forbidden(path):
            count += 1
        elif path in PLACEHOLDERS:
            # Inspect the indexed blob, not the potentially different working copy.
            if subprocess.check_output(["git", "show", ":" + path]):
                count += 1
    if count:
        print(f"Data guard failed: {count} prohibited tracked path(s).", file=sys.stderr)
        return 1
    print("Data guard passed (path check only; not a content or history audit).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
