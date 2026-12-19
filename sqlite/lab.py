"""A restore drill for one fixed SQLite inventory checkpoint. Python 3.12."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory


FORMAT = "stock-restore-v1"
HERE = Path(__file__).resolve().parent
EXPECTED = {"held": "STALE", "writer": "MATCH", "renewed": "MATCH",
            "edited": "DIVERGED", "mirror": "WRONG_SOURCE"}


def label(value):
    return isinstance(value, str) and value.isprintable() and value.strip() == value and bool(value)


def count(value):
    return type(value) is int and 0 <= value <= 2**63 - 1


def valid(record, *, copy=False):
    fields = {"source", "revision", "rows"}
    if copy:
        fields.add("integrity_check")
    if not isinstance(record, dict) or record.keys() != fields:
        return False
    if not label(record["source"]) or not count(record["revision"]):
        return False
    if not isinstance(record["rows"], list):
        return False
    seen = set()
    for row in record["rows"]:
        if not isinstance(row, list) or len(row) != 2:
            return False
        sku, qty = row
        if not label(sku) or sku in seen or not count(qty):
            return False
        seen.add(sku)
    return True


def verdict(witness, candidate):
    """Compare observed inventories at a fixed boundary. Never infer a missing field."""
    if not valid(witness) or not valid(candidate, copy=True):
        return "UNKNOWN"
    check = candidate["integrity_check"]
    if not isinstance(check, list) or not check or not all(map(label, check)):
        return "UNKNOWN"
    if check != ["ok"]:
        return "DAMAGED"
    if candidate["source"] != witness["source"]:
        return "WRONG_SOURCE"
    if candidate["revision"] < witness["revision"]:
        return "STALE"
    if candidate["revision"] > witness["revision"]:
        return "AHEAD"
    return "MATCH" if dict(candidate["rows"]) == dict(witness["rows"]) else "DIVERGED"


def open_db(path, *, readonly=False):
    name = path.as_uri() + "?mode=ro" if readonly else path
    return closing(sqlite3.connect(name, uri=readonly, isolation_level=None))


def inventory(db):
    # The caller keeps a read transaction open across BOTH statements.
    [(source, revision)] = db.execute("SELECT source, revision FROM marker")
    rows = db.execute("SELECT sku, qty FROM stock ORDER BY sku")
    return dict(source=source, revision=revision, rows=[list(r) for r in rows])


def reopen(path, *, check):
    with open_db(path, readonly=True) as db:
        db.execute("BEGIN")
        result = inventory(db)
        if check:
            result["integrity_check"] = [r[0] for r in db.execute("PRAGMA integrity_check")]
        return result


def capture():
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        live = root / "live.db"
        files = {name: root / (name + ".db") for name in EXPECTED}

        def backup(source, name):
            with open_db(files[name]) as destination:
                source.backup(destination)

        with open_db(live) as writer:
            if writer.execute("PRAGMA journal_mode=WAL").fetchone() != ("wal",):
                raise RuntimeError("WAL mode unavailable")
            writer.execute("PRAGMA wal_autocheckpoint=0")
            writer.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE marker(source TEXT NOT NULL, revision INTEGER NOT NULL);
                CREATE TABLE stock(sku TEXT PRIMARY KEY NOT NULL, qty INTEGER NOT NULL);
                INSERT INTO marker VALUES ('depot-A', 41);
                INSERT INTO stock VALUES ('bolt', 3), ('nut', 7);
                COMMIT;
            """)
            if writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
                raise RuntimeError("Initial checkpoint busy")
            with open_db(live, readonly=True) as reader:
                reader.execute("BEGIN")
                before = inventory(reader)  # The first read establishes the snapshot.
                writer.executescript("""
                    BEGIN IMMEDIATE;
                    UPDATE stock SET qty = 10 - qty;
                    UPDATE marker SET revision = 42;
                    COMMIT;
                """)
                # A separate observer sees the committed target. No more source writes.
                witness = reopen(live, check=False)
                if inventory(reader) != before or before["revision"] != 41:
                    raise RuntimeError("Reader did not retain revision 41")
                backup(reader, "held")
                backup(writer, "writer")
                reader.execute("ROLLBACK")  # Only the lab's own read transaction.
                backup(reader, "renewed")
                backup(writer, "edited")
                backup(writer, "mirror")

        # Two deliberate controls. Modify only copies after closing the live database.
        with open_db(files["edited"]) as db:
            db.execute("UPDATE stock SET qty = 5")
        with open_db(files["mirror"]) as db:
            db.execute("UPDATE marker SET source = 'depot-B'")
        copies = {name: reopen(path, check=True) for name, path in files.items()}
        return dict(format=FORMAT, witness=witness, copies=copies)


def unique_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate JSON key")
    return obj


def compare(data):
    if (not isinstance(data, dict) or set(data) != {"format", "witness", "copies"}
            or data["format"] != FORMAT or not isinstance(data["copies"], dict)
            or not data["copies"] or not all(map(label, data["copies"]))):
        raise ValueError("Expected a stock-restore-v1 document with named copies")
    return {name: verdict(data["witness"], item) for name, item in data["copies"].items()}


def encoded(data):
    return (json.dumps(data, indent=2, ensure_ascii=True) + "\n").encode("ascii")


def test(data):
    target = data["witness"]
    good = data["copies"]["writer"]
    if target != dict(source="depot-A", revision=42, rows=[["bolt", 7], ["nut", 3]]):
        raise RuntimeError("Unexpected target")
    if compare(data) != EXPECTED or encoded(data) != (HERE / "evidence/measured.json").read_bytes():
        raise RuntimeError("Live drill differs from the published capture")
    cases = [
        (dict(good, rows=good["rows"][::-1]), "MATCH"),
        (dict(good, rows=good["rows"][:1]), "DIVERGED"),
        (dict(good, rows=[["Bolt", 7], ["nut", 3]]), "DIVERGED"),
        (dict(good, revision=43), "AHEAD"),
        (dict(good, source="depot-B", revision=41), "WRONG_SOURCE"),
        (dict(good, integrity_check=["missing index entry"]), "DAMAGED"),
        (dict(good, integrity_check=[]), "UNKNOWN"),
        (dict(good, integrity_check="ok"), "UNKNOWN"),
        (dict(good, rows=[["bolt", 7], ["bolt", 7]]), "UNKNOWN"),
        (dict(good, rows=[["bolt", True]]), "UNKNOWN"),
        (dict(good, rows=[["bolt", -1]]), "UNKNOWN"),
        (dict(good, revision=42.0), "UNKNOWN"),
        (dict(good, revision=True), "UNKNOWN"),
        (dict(good, extra_field=0), "UNKNOWN"),
        ({k: v for k, v in good.items() if k != "revision"}, "UNKNOWN"),
    ]
    for i, (candidate, expected) in enumerate(cases, 1):
        if verdict(target, candidate) != expected:
            raise RuntimeError(f"Decision check {i} failed")
    if verdict({}, good) != "UNKNOWN":
        raise RuntimeError("Accepted a missing witness")
    try:
        json.loads('{"rows": [], "rows": []}', object_pairs_hook=unique_object)
    except ValueError:
        pass
    else:
        raise RuntimeError("Accepted duplicate JSON keys")
    return len(cases) + 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", type=Path, help="save a fresh drill to a new JSON file")
    mode.add_argument("--check", type=Path, help="compare a local evidence JSON file")
    mode.add_argument("--self-test", action="store_true", help="rerun and compare with measured.json")
    parser.add_argument("--only", help="select one candidate in --check mode")
    parser.add_argument("--json", action="store_true", help="print only the verdict map")
    args = parser.parse_args()
    if args.only is not None and args.check is None:
        parser.error("--only requires --check")
    if args.check is None:
        data = capture()
    else:
        data = json.loads(args.check.read_bytes(), object_pairs_hook=unique_object)
    results = compare(data)
    if args.only is not None:
        if args.only not in results:
            parser.error("Unknown candidate")
        results = {args.only: results[args.only]}
    if args.check is None and results != EXPECTED:
        raise RuntimeError("Drill outcomes changed")
    if args.write:
        with args.write.open("xb") as file:
            file.write(encoded(data))
    tested = test(data) if args.self_test else 0
    if args.json:
        print(json.dumps(results))
    else:
        for name, result in results.items():
            print(f"{name:<12} {result}")
        if tested:
            print(f"PASS 5 reopened databases, exact evidence replay and {tested} controls")
    return int(args.check is not None and any(r != "MATCH" for r in results.values()))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, sqlite3.Error, RuntimeError, RecursionError) as error:
        print(f"Cannot evaluate evidence ({type(error).__name__}): {error}", file=sys.stderr)
        raise SystemExit(2) from None
