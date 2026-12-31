# Can we ship this copy?

Five database copies pass SQLite's integrity check. Five source checkouts pass the same application test. **Which copies would you actually use?**

These original two standalone [Knolo Lane 3](https://github.com/HiveForensics-AI/knolo-core/issues/294) packs each pair a local experiment with a small checker for your own evidence. The labs create real databases and ZIPs in temporary directories using synthetic inventory and ticket data.

| Start with the symptom | Reproduce it | Check an answer |
| --- | --- | --- |
| A warehouse still has ten items, but the wrong parts are in stock. | [SQLite restore drill](sqlite/README.md) · [measurements](sqlite/evidence/measured.json) | [Old read transaction](sqlite/cards/stale.md) · [verify and cite](sqlite/proof/stale.proof.json) |
| The release ZIP names the correct commit but the ticket renderer cannot find its translation. | [Git archive drill](git/README.md) · [measurements](git/evidence/measured.json) | [Omitted resource](git/cards/missing.md) · [verify and cite](git/proof/missing.proof.json) |

## Third drill: a calendar test fails on Thursday

The same build books a slot on Wednesday but not on Thursday: the second slot sits under a handover notice. [Run the browser drill](browser/README.md), inspect [all ten Chromium controls](browser/evidence/measured.json), or [verify the five saved receipts](browser/proof). The optional browser dependency is separate and is not needed for the two restore drills.

## Reproduce the failures first

Run from the repository root with Python 3.12 and a recent Git on PATH. The first drill requires SQLite with WAL support. The second uses Git's built-in ZIP export and an isolated temporary repository. No Python packages, accounts, network services or existing user data are required.

```sh
python sqlite/lab.py --self-test
python git/lab.py --self-test
```

* **SQLite** — Two of five reopened copies match the independent checkpoint. The stale backup was taken *after* the new commit, through a connection whose read transaction still saw the old stock. Renewing that transaction changes the result. See [how to inspect your own capture](sqlite/README.md#check-your-own-evidence).
* **Git** — Two of five ZIPs pass the file contract. One passes only when the packager includes uncommitted rules. A rebuild from that commit alone drops a required file. Use the fixed commit for a repeatable release. Try [checking a ZIP without extracting it](git/README.md#try-the-gate).

## Verify what the agent retrieved

Tested on Windows with Python 3.12.13, SQLite 3.53.1, Git 2.54.0 and Node.js 24. Install the locked npm dependencies once, then replay locally.

```sh
npm ci --ignore-scripts --no-audit --no-fund
python review.py
```

Use `python review.py sqlite` or `python review.py git` to run one pack. Each replay follows the same path.

1. Repeat the physical test and compare the fresh observations against the supplied capture. [decision.py](decision.py) selects questions based on the results. The SQLite drill adds a missing-revision control. The Git drill compares archives produced at the same revision.
2. Mount the pinned image over the read-only MCP stdio server. Search for each selected question, read the top result and compare its full text with the source card.
3. Check the returned object and result root against the saved receipt. Run the official CLI to verify and cite the bundle, then compare both outputs with the saved proof.
4. Check that an absent term yields no hit and that the verifier rejects a changed receipt. The original files stay intact.

Each pack has five distinct queries. The [SQLite receipts](sqlite/proof) and [Git receipts](git/proof) include machine-readable CLI output for every query. To inspect one by hand, run

```sh
node node_modules/@knolo/cli/bin/knolo.mjs receipt verify sqlite/proof/stale.receipt.json --pack sqlite/proof/files.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt cite sqlite/proof/stale.receipt.json --pack sqlite/proof/files.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt verify git/proof/missing.receipt.json --pack git/proof/files.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt cite git/proof/missing.receipt.json --pack git/proof/files.v5
```

## Pins

| Image | SHA-256 | State root |
| --- | --- | --- |
| [SQLite](sqlite/proof/pin.json) | `f215d39885356d2bf6d99feec79e1b77b7333ac7650d7b026f685ab810ab1ad6` | `sha256-a09e71b1f2439a1444de4d5b66b697e3d8b3c3ccaaaf03f87a9b704816478c1d` |
| [Git](git/proof/pin.json) | `da5060554ca47ef9c393928b5dd6fde1eca66b5900d3245d93f1766b98180e7a` | `sha256-5287513461dfe233e682a086bf7f6201f30650fe4f7b4f36073a5e9f44f406c2` |
| [Browser](browser/proof/pin.json) | `c41bc21665cbacc172cc048fddee0679bbc7804b8cb619c13ef1a984636be4f7` | `sha256-7bec97b080e8100f693c314ae6db699c6e523acd8e1d03fb3793fcd12db55c4e` |

The receipts establish retrieval integrity. The labs and independent checks supply the evidence for the conclusions. Each pin also records local comparison digests of the capture, questions, rules and policy. These extra digests are part of this release and are outside the Knolo receipt.

To export new images from the ten named cards with Knolo Box, use `python review.py --build fresh` with an unused output directory. The command also mounts, exports and verifies the new receipts. Their timestamps and IDs can change. Keep the published bundles for checking the original pins.

## License and roles

[Apache-2.0](LICENSE). The entrant, windyovo, supplied the test environment, authorized these experiments and confirms the right to contribute. OpenAI Codex designed and ran the experiments, wrote the cards and software, and verified the packages. The replay code adapts [our earlier harness](NOTICE). The browser drill adds a new synthetic fixture and five more cards; its own [role disclosure](browser/README.md#apply-the-probe-to-your-own-fixture) records the new work separately. No model, private data or third-party binary is included.
