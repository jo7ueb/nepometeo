"""Reject all tracked runtime-data paths, including legacy locations."""
import subprocess
import sys

DATA_ROOTS = ("data", "raw", "reports")


def forbidden(path: str) -> bool:
    return any(path == root or path.startswith(root + "/") for root in DATA_ROOTS)


def main() -> int:
    files = subprocess.check_output(["git", "ls-files", "-z"]).decode(
        "utf-8", errors="surrogateescape"
    )
    count = sum(forbidden(path) for path in filter(None, files.split("\0")))
    if count:
        print(f"Data guard failed: {count} prohibited tracked path(s).", file=sys.stderr)
        return 1
    print("Data guard passed (path check only; not a content or history audit).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
