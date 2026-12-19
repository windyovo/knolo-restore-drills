# Which healthy backup has the right stock?

Five SQLite databases reopen cleanly. All five contain two SKUs and ten items. Only two match the requested inventory.

This drill gives a recovery operator a way to test **which commit a copy actually represents**. A reader pins an old snapshot, another connection moves four units between SKUs, then both connections use the SQLite backup API. All backup calls begin **after** the writer commits. The difference survives closing and reopening the files.

## Run the drill

Use Python 3.12 with SQLite WAL support in a local temporary directory. No third-party Python packages, network or existing database are needed.

```sh
python lab.py --self-test
python lab.py --write new-capture.json
```

The self-test rebuilds every database, compares the filtered evidence byte for byte with [measured.json](evidence/measured.json) and runs 17 additional checks. The second command writes an independent capture to an unused filename. Only the logical measurements are expected to reproduce. SQLite page layouts may differ.

## What changed?

An observer on a **third connection** reads the target marker and all rows in one transaction after commit 42. The target is depot-A, seven bolts and three nuts. No more writes occur on the source. Every copy below returns `ok` from `PRAGMA integrity_check`.

| Copy | Source | Revision | Bolts | Nuts | Decision |
| --- | --- | ---: | ---: | ---: | --- |
| held | depot-A | 41 | 3 | 7 | [STALE](cards/stale.md) |
| writer | depot-A | 42 | 7 | 3 | [MATCH](cards/match.md) |
| renewed | depot-A | 42 | 7 | 3 | [MATCH](cards/match.md) |
| edited | depot-A | 42 | 5 | 5 | [DIVERGED](cards/diverged.md) |
| mirror | depot-B | 42 | 7 | 3 | [WRONG_SOURCE](cards/source.md) |

**Held vs. renewed** isolates the lifetime of the read transaction. The first SELECT in the held transaction established snapshot 41. Ending that lab read transaction lets the same connection see 42. This is [SQLite snapshot isolation](https://sqlite.org/isolation.html) in action. The two additional controls, edited and mirror, are deliberately modified copies. SQLite did not spontaneously change their data.

## Check your own evidence

The checker reads local JSON only. Use the [capture](evidence/measured.json) as a template. Capture the intended checkpoint independently of the candidate, then inspect the reopened copy. Keep an original witness separately from the comparison document. Never reconstruct the target from the candidate.

```sh
python lab.py --check evidence/measured.json --only renewed
python lab.py --check evidence/measured.json --only held
python lab.py --check evidence/measured.json --json
```

In check mode exit 0 requires every selected copy to match. Exit 1 holds at least one copy for review. Exit 2 indicates an invalid document, usage error or failed run. The examples above return 0, 1 and 1. Without `--only`, check mode evaluates every named copy. Without `--check`, the script runs the synthetic drill and expects the deliberate failures.

- Use exactly `format`, `witness` and `copies` at the top level. Set `format` to `stock-restore-v1`. Give each copy a unique name.
- Each observation has a stable `source`, a nonnegative `revision` and complete `rows` of `[sku, qty]` pairs. Require a single ordered history per source, with the marker advanced in the same transaction as every stock change. Use a new source identifier for an independent branch.
- Identifiers are exact, case-sensitive printable strings without outer whitespace. SKUs must be unique. Quantities and revisions are nonnegative SQLite integers. Row order does not matter. Duplicate JSON keys are rejected.
- Copies also carry `integrity_check`, the full array of first-column strings from [SQLite's consistency check](https://sqlite.org/pragma.html#pragma_integrity_check). Only `["ok"]` passes. A nonempty diagnostic blocks the candidate. Missing fields, duplicate SKUs and later revisions also [require review](cards/unknown.md).

This is an exact checkpoint comparison for a small stock ledger. It cannot prove the source label is genuine, detect omissions shared by both observations, establish freshness after the target time, or certify other tables and application behavior. The [online backup API](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup) is exercised directly. The exercise makes no claim about crash recovery or copying database files by hand.

## Knowledge cards

[routes.json](routes.json) maps findings to troubleshooting cards. [queries.json](queries.json) gives a separate retrieval query for each card. In particular, a later revision, a failing integrity report and incomplete evidence lead to the same pause card with distinct next steps. A verified receipt establishes what text was retrieved. Reproduce the inventory decisions separately with `lab.py`.
