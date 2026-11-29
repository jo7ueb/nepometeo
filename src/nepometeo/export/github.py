"""Explicitly authorized, local-only GitHub and Actions acquisition."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from nepometeo.contract import Period, parse_utc, validate_manifest
from nepometeo.data_paths import DataPaths

REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
ALIAS = re.compile(r"[A-Za-z0-9_-]{1,64}")
FILES = {
    "github": ("pulls", "issues", "commits"),
    "actions": ("runs", "jobs"),
}


class AcquisitionError(Exception):
    """Only controlled reason codes, never API payloads."""


def utc(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def gh_get(endpoint):
    env = dict(os.environ, GH_DEBUG="", GH_PROMPT_DISABLED="1")
    try:
        result = subprocess.run(
            ["gh", "api", "--method", "GET", endpoint],
            capture_output=True, check=False, timeout=120, env=env,
        )
    except subprocess.TimeoutExpired:
        raise AcquisitionError("timeout") from None
    except OSError:
        raise AcquisitionError("not_available") from None
    if result.returncode:
        # Inspect privately; never emit stderr or raw responses.
        err = result.stderr.lower()
        if b"rate limit" in err or b"http 429" in err:
            reason = "rate_limited"
        elif b"http 403" in err or b"http 401" in err or b"http 404" in err:
            reason = "permission_denied"
        else:
            reason = "page_failed"
        raise AcquisitionError(reason)
    try:
        return json.loads(result.stdout)
    except (ValueError, UnicodeError):
        raise AcquisitionError("invalid_response") from None


def fields(obj, names):
    if not isinstance(obj, dict):
        raise AcquisitionError("invalid_response")
    return {key: obj.get(key) for key in names.split()}


def login(obj):
    return obj.get("login") if isinstance(obj, dict) else None


def stamp(obj, key):
    value = obj.get(key)
    return parse_utc(value) if value is not None else None


def overlaps(obj, period, start="created_at", end="closed_at"):
    first, last = stamp(obj, start), stamp(obj, end)
    if first is None:
        raise AcquisitionError("invalid_response")
    return first < period.end and (last is None or last >= period.start)


class Collector:
    def __init__(self, repo, alias, period, get=gh_get):
        if not REPO.fullmatch(repo) or not ALIAS.fullmatch(alias):
            raise ValueError("invalid repository or alias")
        if any(part in {".", ".."} for part in repo.split("/")):
            raise ValueError("invalid repository")
        self.prefix = "repos/" + repo
        self.alias = alias
        self.period = period
        self.get = get
        self.rows = {name: {} for names in FILES.values() for name in names}
        self.reasons = {source: set() for source in FILES}
        self.successes = {source: 0 for source in FILES}

    def object(self, path):
        obj = self.get(self.prefix + "/" + path)
        if not isinstance(obj, dict):
            raise AcquisitionError("invalid_response")
        return obj

    def pages(self, path, key=None):
        join = "&" if "?" in path else "?"
        page = 1
        while True:
            obj = self.get(f"{self.prefix}/{path}{join}per_page=100&page={page}")
            items = obj.get(key) if key and isinstance(obj, dict) else obj
            if not isinstance(items, list) or len(items) > 100:
                raise AcquisitionError("invalid_response")
            for item in items:
                if not isinstance(item, dict):
                    raise AcquisitionError("invalid_response")
                yield item
            if len(items) < 100:
                return
            page += 1

    def attempt(self, source, operation):
        try:
            operation()
            return True
        except AcquisitionError as exc:
            self.reasons[source].add(str(exc))
        except (KeyError, TypeError, ValueError, AttributeError):
            self.reasons[source].add("invalid_response")
        return False

    def put(self, kind, key, row):
        if key is None or (isinstance(key, tuple) and None in key):
            raise AcquisitionError("invalid_response")
        self.rows[kind][key] = {"repo_id": self.alias, **row}

    def pull(self, summary):
        number = summary["number"]
        # Save the listing evidence even when detail/review retrieval fails.
        row = fields(summary, "number created_at updated_at closed_at merged_at state")
        row["author"] = login(summary.get("user"))
        for side in ("head", "base"):
            row[side] = fields(summary.get(side) or {}, "ref sha")
        self.put("pulls", number, row)
        detail = self.object(f"pulls/{number}")
        row.update(fields(detail, "additions deletions changed_files review_comments commits"))
        self.put("pulls", number, row)

        def reviews():
            row["reviews"] = []
            for item in self.pages(f"pulls/{number}/reviews"):
                review = fields(item, "id state submitted_at commit_id")
                review["author"] = login(item.get("user"))
                row["reviews"].append(review)

        def files():
            row["files"] = []
            for item in self.pages(f"pulls/{number}/files"):
                row["files"].append(fields(item, "filename status additions deletions changes"))
            # REST exposes at most 3000 PR files.
            if detail.get("changed_files", 0) > len(row["files"]):
                raise AcquisitionError("partial_coverage")

        def checks():
            sha = row["head"]["sha"]
            if not sha:
                raise AcquisitionError("missing_input")
            row["check_runs"] = []
            for item in self.pages(f"commits/{sha}/check-runs?filter=all", "check_runs"):
                row["check_runs"].append(fields(
                    item, "id name status conclusion started_at completed_at head_sha",
                ))
            row["statuses"] = []
            for item in self.pages(f"commits/{sha}/statuses"):
                row["statuses"].append(fields(item, "id state context created_at updated_at"))

        for operation in (reviews, files, checks):
            self.attempt("github", operation)
        self.put("pulls", number, row)

    def pulls(self):
        for item in self.pages("pulls?state=all"):
            if overlaps(item, self.period):
                self.attempt("github", lambda item=item: self.pull(item))

    def issues(self):
        for item in self.pages("issues?state=all"):
            if "pull_request" not in item and overlaps(item, self.period):
                self.put("issues", item["number"], fields(
                    item, "number created_at closed_at updated_at state",
                ))

    def commits(self):
        # Repository default-branch history; not every ephemeral branch.
        for item in self.pages(
            f"commits?since={utc(self.period.start)}&until={utc(self.period.end)}"
        ):
            def collect(item=item):
                sha = item["sha"]
                metadata = item["commit"]
                when = metadata["committer"]["date"]
                if not self.period.contains(parse_utc(when)):
                    return
                row = {
                    "sha": sha, "date": when, "author": login(item.get("author")),
                    "author_date": metadata["author"]["date"],
                    "parents": [p["sha"] for p in item.get("parents", [])],
                }
                self.put("commits", sha, row)
                detail = self.object(f"commits/{sha}")
                row.update(fields(detail.get("stats"), "additions deletions total"))
                self.put("commits", sha, row)
            self.attempt("github", collect)

    def run(self, summary, number):
        run_id = summary["id"]
        item = summary if number == summary["run_attempt"] else self.object(
            f"actions/runs/{run_id}/attempts/{number}"
        )
        row = fields(
            item, "id created_at updated_at run_started_at event conclusion status head_sha",
        )
        row.update(run_attempt=number, actor=login(item.get("actor")),
                   triggering_actor=login(item.get("triggering_actor")))
        self.put("runs", (run_id, number), row)
        for job in self.pages(f"actions/runs/{run_id}/attempts/{number}/jobs", "jobs"):
            projected = fields(
                job, "id name status conclusion runner_name runner_group_name "
                "runner_id runner_group_id labels started_at completed_at head_sha",
            )
            projected.update(run_id=run_id, run_attempt=number)
            self.put("jobs", (run_id, number, job["id"]), projected)

    def runs(self):
        # No created filter: filtered Actions searches can be capped at 1000,
        # and attempts of older runs can fall in the requested interval.
        for item in self.pages("actions/runs", "workflow_runs"):
            if not overlaps(item, self.period, end="updated_at"):
                continue
            count = item.get("run_attempt")
            if type(count) is not int or count < 1:
                self.reasons["actions"].add("invalid_response")
                continue
            for number in range(1, count + 1):
                self.attempt("actions", lambda item=item, n=number: self.run(item, n))

    def collect(self):
        for source, operation in (
            ("github", self.pulls), ("github", self.issues),
            ("github", self.commits), ("actions", self.runs),
        ):
            if self.attempt(source, operation):
                self.successes[source] += 1
        return self

    def save(self, paths, acquisition_id, collected_at):
        if not ALIAS.fullmatch(acquisition_id):
            raise ValueError("invalid acquisition ID")
        paths.initialize()
        manifests = []
        for source, kinds in FILES.items():
            target = paths.directory("private/raw") / source / self.alias / acquisition_id
            if target.resolve() != target:
                raise ValueError("symbolic link in acquisition path")
            target.mkdir(parents=True, exist_ok=False)
            artifacts = []
            reasons = sorted(self.reasons[source])
            # Default retention is not evidence of actual repository retention.
            # For older periods explicitly flag unverified historical coverage.
            if source == "actions" and self.period.start < collected_at - timedelta(days=90):
                reasons = sorted(set(reasons) | {"partial_coverage"})
            failed = bool(reasons) and not self.successes[source] and not any(
                self.rows[kind] for kind in kinds
            )
            for kind in (() if failed else kinds):
                rows = list(self.rows[kind].values())
                payload = b"".join(
                    (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
                    for row in rows
                )
                name = kind + ".jsonl"
                with (target / name).open("xb") as stream:
                    stream.write(payload)
                artifacts.append({
                    "file_name": name, "sha256": hashlib.sha256(payload).hexdigest(),
                    "size_bytes": len(payload), "record_count": len(rows),
                })
            manifest = {
                "schema_version": 2, "source": source, "source_id": self.alias,
                "source_scope": [self.alias], "source_version": None,
                "period_start": utc(self.period.start), "period_end": utc(self.period.end),
                "collected_at": utc(collected_at), "acquisition_id": acquisition_id,
                "status": "failed" if failed else ("partial" if reasons else "complete"),
                "record_count": sum(a["record_count"] for a in artifacts),
                "missing_reasons": reasons, "units": {}, "artifacts": artifacts,
            }
            validate_manifest(manifest)
            with (target / "manifest.json").open("x", encoding="utf-8") as stream:
                json.dump(manifest, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            manifests.append(manifest)
        return manifests


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="owner/name (operator-approved)")
    parser.add_argument("--source-id", required=True, help="local pseudonym")
    parser.add_argument("--start", required=True, help="inclusive UTC timestamp")
    parser.add_argument("--end", required=True, help="exclusive UTC timestamp")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--data-root")
    parser.add_argument("--execute", action="store_true", help="explicit acquisition consent")
    args = parser.parse_args(argv)
    try:
        period = Period(parse_utc(args.start), parse_utc(args.end))
        paths = DataPaths.resolve(args.repository_root, override=args.data_root)
        collector = Collector(args.repo, args.source_id, period)
        if not args.execute:
            print("dry-run: no network requests or data writes")
            return 0
        paths.initialize()
        manifests = collector.collect().save(paths, uuid.uuid4().hex, datetime.now(UTC))
        return 1 if any(m["status"] != "complete" for m in manifests) else 0
    except (ValueError, OSError):
        # No raw paths, remote URLs or payloads in stdout/stderr.
        print("acquisition failed: invalid configuration or local storage error")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
