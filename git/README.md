# The parcel that lost its label

The ticket renderer passes its checkout test. The release advertises the expected commit in two places. A customer still cannot print **Parcels: 3** because the English label was left out of the ZIP.

This drill reproduces that failure with real Git archives. [gate.py](gate.py) also checks your own ZIP against a separate shipping contract. It reads the archive directly, without extracting files, importing application code or calling Git.

## Run the drill

From this directory, with Python 3.12 and Git on PATH, run:

```sh
python lab.py --self-test
```

The lab creates a temporary repository using an empty template, a fictional identity and a fixed date. It disables global and system Git configuration, writes two commits and runs the same source check five times. All five checkout tests pass. The package results differ.

| Run | What changed | Package | Ask the pack |
| --- | --- | --- | --- |
| broken | A committed export-ignore rule excludes a tracked translation | FAIL | [Which file vanished?](cards/missing.md) |
| dirty | Remove the offending rule on disk and archive HEAD again | FAIL | [Why did the edit have no effect?](cards/dirty.md) |
| override | Repeat with `--worktree-attributes` at the same commit | PASS | [Can one ID describe two deliveries?](cards/override.md) |
| fixed | Commit the rules and archive the new HEAD normally | PASS | [Which omission is allowed?](cards/optional.md) |
| tree | Archive the new commit's tree instead of the commit | FAIL | [Why did the marker survive?](cards/tree.md) |

The override passes the file contract. A colleague rebuilding from its commit alone will reproduce the broken package. **Ship the fixed commit.** Compare the issue and the workaround using [Git's archive documentation](https://git-scm.com/docs/git-archive#_attributes).

The same command runs fourteen controls, including a stale stamp, a conflicting ZIP comment, a duplicate translation, a symlink in place of a file and a missing prefix. Four controls run the actual gate CLI against small ZIPs. A relative prefix passes, while drive-qualified names, a drive-qualified prefix and repeated JSON keys must return UNKNOWN. An intentional package failure is a successful experiment when it matches the prediction.

## Try the gate

Generate the five samples in a new directory. The two commands after that check a passing archive and a failing archive against the same release ID.

```sh
python lab.py --samples demo
python gate.py demo/fixed.zip --expect 5a805a0c18b4322be679216b90428a274120205d
python gate.py demo/tree.zip --expect 5a805a0c18b4322be679216b90428a274120205d
```

The second ZIP contains both required files. Its revision field still reads `$Format:%H$` and it has no ZIP comment. For a fresh copy of the [observations](evidence/measured.json), use `python lab.py --write fresh.json`. The report records stable fields. Raw ZIP timestamps can vary.

## Check your own release

Copy [contract.json](contract.json) outside the ZIP. Edit its lists and stamp path for your release. Put `$Format:%H$` on the only line of the stamp file, with an optional LF, and set `REVISION export-subst` in the committed `.gitattributes` if the path is REVISION. A release pipeline should supply the expected full lowercase commit ID independently.

```sh
python gate.py release.zip --contract my-contract.json --expect YOUR_FULL_COMMIT_ID --prefix drop/
```

Omit `--prefix` for an archive without a wrapper directory. Use relative, case-sensitive paths with forward slashes in the contract and prefix. Windows drive designators are rejected on every platform. JSON field names must be unique after decoding, so a second `required` list cannot silently replace the first one. The gate accepts a full 40- or 64-digit hexadecimal ID. It expects a Git commit ZIP where both the archive comment and the stamp contain that ID.

| Exit | Result | Meaning |
| ---: | --- | --- |
| 0 | PASS | All required files were readable and both revision fields matched. |
| 1 | FAIL | At least one required path was missing or revision evidence failed. |
| 2 | UNKNOWN | Check input arguments, contract, ZIP format, duplicate paths, unsupported members or read limits. |

The gate checks required files and the stamp as nonempty regular files of at most 8 MiB each. Only presence is reported for optional names. Other entries are out of scope. The check cannot validate business logic, authenticate the publisher or establish why an arbitrary ZIP is incomplete. For example, two files with different translations can both pass. Use it as a focused CI check on trusted build artifacts.

The [search questions](queries.json) map observations to five original cards. Run the parent project's Knolo replay to check which card an agent retrieved. The package findings come from the experiment and the explicit contract.
