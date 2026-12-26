"""Local release reconciliation for one repository and target, using trusted synthetic records."""

import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory


def open_db(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS requests (
            seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL,
            sha TEXT NOT NULL, tested_deploy TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS receipts (
            request_id TEXT PRIMARY KEY NOT NULL REFERENCES requests(id),
            run INTEGER NOT NULL, attempt INTEGER NOT NULL, deploy TEXT UNIQUE NOT NULL,
            observed_sha TEXT NOT NULL, UNIQUE(run, attempt)
        );
    """)
    return db


def require_text(*fields):
    if not all(isinstance(v, str) and v and v == v.strip() for v in fields):
        raise ValueError("missing or invalid identifier")


def register(db, request, sha, tested_deploy):
    """Record intent outside the workflow before dispatch. Exact duplicates are harmless."""
    require_text(request, sha, tested_deploy)
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("expected a full commit SHA")
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT sha, tested_deploy FROM requests WHERE id=?", (request,)).fetchone()
        if old is None:
            db.execute("INSERT INTO requests(id,sha,tested_deploy) VALUES(?,?,?)",
                       (request, sha, tested_deploy))
        elif old != (sha, tested_deploy):
            raise ValueError("request ID already bound to another intent")


def unresolved(db):
    return [r[0] for r in db.execute("""
        SELECT id FROM requests LEFT JOIN receipts ON request_id=id
        WHERE request_id IS NULL ORDER BY seq
    """)]


def confirm(db, request, run, attempt, release, observed_sha, *, live_deploy, protected_build):
    """Record a completed observation. Callers verify build origin and target independently."""
    require_text(request, release["source_deploy_id"], release["deploy_id"],
                 release["commit_sha"], observed_sha, live_deploy)
    if live_deploy != release["deploy_id"]:
        raise ValueError("different deploy is live")
    if protected_build is not True:
        raise ValueError("require a reviewed build from a protected source")
    if any(type(n) is not int or n < 1 for n in (run, attempt)):
        raise ValueError("invalid run or attempt")
    with db:
        db.execute("BEGIN IMMEDIATE")
        expected = db.execute("SELECT sha, tested_deploy FROM requests WHERE id=?", (request,)).fetchone()
        if expected != (release["commit_sha"], release["source_deploy_id"]) or observed_sha != release["commit_sha"]:
            raise ValueError("unmatched request, source deploy or running revision")
        proof = (run, attempt, release["deploy_id"], observed_sha)
        old = db.execute("SELECT run, attempt, deploy, observed_sha FROM receipts WHERE request_id=?",
                         (request,)).fetchone()
        if old == proof:
            return "already recorded"
        if old is not None:
            raise ValueError("conflicting receipt")
        if unresolved(db)[0] != request:
            raise ValueError("earlier request unresolved")
        db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)", (request, *proof))
    return "recorded"


def release_record(name, sha):
    return dict(commit_sha=sha, source_deploy_id="dev-" + name, deploy_id="prod-" + name)


def example(path):
    db = open_db(path)
    try:
        for name, sha in (("A", "a"*40), ("B", "b"*40), ("C", "b"*40)):
            register(db, name, sha, "dev-" + name)
        confirm(db, "A", 101, 1, release_record("A", "a"*40), "a"*40, live_deploy="prod-A", protected_build=True)
    finally:
        db.close()
    db = open_db(path)
    try:
        result = {"after_reopen": unresolved(db)}
        # A reviewer has reconciled the missing B and verified a replacement's actual result.
        for name, run in (("B", 104), ("C", 105)):
            result[name] = confirm(db, name, run, 1, release_record(name, "b"*40), "b"*40,
                                   live_deploy="prod-" + name, protected_build=True)
        result["repeat_C"] = confirm(db, "C", 105, 1, release_record("C", "b"*40), "b"*40,
                                     live_deploy="prod-C", protected_build=True)
        result["receipts"] = db.execute("SELECT count(*) FROM receipts").fetchone()[0]
        result["remaining"] = unresolved(db)
        return result
    finally:
        db.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(example(Path(tmp) / "example.sqlite"), indent=2))
