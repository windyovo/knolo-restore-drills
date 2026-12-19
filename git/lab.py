"""A tracked file passes the source check. Does the release ZIP still contain it?"""

import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

from gate import DEFAULT, check_zip, load_contract


RULES = b"tests/ export-ignore\nREVISION export-subst\n"
BAD = RULES + b"labels/en.json export-ignore\n"
LABEL = "labels/en.json"
SAMPLE = "tests/sample.json"
FILES = {
    "ticket.txt": b"{label}: {count}\n",
    LABEL: b'{"units": "Parcels"}\n',
    SAMPLE: b'{"count": 3, "expected": "Parcels: 3"}\n',
    "REVISION": b"$Format:%H$\n",
    ".gitattributes": BAD,
}
CONTRACT = load_contract(DEFAULT)


def isolated_env(home):
    # Block inherited repository, configuration, signing and template overrides.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home),
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_ATTR_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
               GIT_CEILING_DIRECTORIES=str(home), LC_ALL="C", TZ="UTC")
    for key in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{key}_NAME"] = "Parcel Example"
        env[f"GIT_{key}_EMAIL"] = "parcel@example.invalid"
        env[f"GIT_{key}_DATE"] = "2025-01-01T12:00:00+0000"
    return env


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run_fixture(home, samples):
    repo, empty = home / "source", home / "empty"
    repo.mkdir()
    empty.mkdir()
    env = isolated_env(home)

    def git(*args):
        return subprocess.run(
            ["git", "-c", "core.autocrlf=false", "-c", "core.filemode=false", *args],
            capture_output=True, check=True, cwd=repo, env=env, timeout=15,
        ).stdout

    git("init", "-q", "--object-format=sha1", "--template=" + str(empty), "-b", "main")
    for path, data in FILES.items():
        (repo / path).parent.mkdir(exist_ok=True, parents=True)
        (repo / path).write_bytes(data)
    git("add", "--", *FILES)
    git("commit", "-qm", "Add parcel ticket")
    cases = []

    def observe(name, *, worktree=False, tree=False):
        git("ls-files", "--error-unmatch", "--", *FILES)
        labels = json.loads((repo / LABEL).read_bytes())
        sample = json.loads((repo / SAMPLE).read_bytes())
        ticket = (repo / "ticket.txt").read_text("utf8").strip()
        rendered = ticket.format(label=labels["units"], count=sample["count"])
        require(rendered == sample["expected"], "source ticket did not render")
        expected = git("rev-parse", "HEAD").decode().strip()
        options = ["--worktree-attributes"] if worktree else []
        data = git("archive", "--format=zip", *options, "HEAD^{tree}" if tree else "HEAD")
        if samples:
            with (samples / (name + ".zip")).open("xb") as handle:
                handle.write(data)
        cases.append({
            "id": name, "source_test": "PASS", "target": "tree" if tree else "commit",
            "worktree_attributes": worktree, "expected_commit": expected,
            "result": check_zip(io.BytesIO(data), expected, CONTRACT),
        })

    observe("broken")
    (repo / ".gitattributes").write_bytes(RULES)
    observe("dirty")
    observe("override", worktree=True)
    git("add", "--", ".gitattributes")
    git("commit", "-qm", "Ship the English label")
    observe("fixed")
    observe("tree", tree=True)
    return {"cases": cases}


def measure(samples=None):
    with tempfile.TemporaryDirectory(prefix="parcel-example-") as path:
        report = run_fixture(Path(path), samples)
    rows = report["cases"]
    a, b, c, d, e = (row["expected_commit"] for row in rows)
    require(a == b == c and c != d and d == e, "unexpected fixture history")
    for row in rows:
        name = row["id"]
        expected = {
            "status": "PASS" if name in ("override", "fixed") else "FAIL",
            "missing": [LABEL] if name in ("broken", "dirty") else [],
            "optional_absent": [SAMPLE],
            "stamp": "literal" if name == "tree" else "match",
            "comment": "absent" if name == "tree" else "match",
        }
        require(row["result"] == expected, "unexpected archive result for " + name)
    return report


class Controls(unittest.TestCase):
    oid = "a" * 40

    def probe(self, stamp=oid, comment=oid, *, duplicate=False, prefix="", expect_prefix="",
              empty=False, link=False):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for key in CONTRACT["required"]:
                entry = zipfile.ZipInfo(prefix + key)
                if key == LABEL and link:
                    entry.create_system = 3
                    entry.external_attr = 0o120777 << 16
                archive.writestr(entry, b"" if key == LABEL and empty else FILES[key])
            if stamp is not None:
                archive.writestr(prefix + "REVISION", stamp + "\n")
            if duplicate:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    archive.writestr(prefix + LABEL, b"second")
            archive.comment = comment.encode()
        return check_zip(buffer, self.oid, CONTRACT, expect_prefix)

    def test_commit_mismatch(self):
        self.assertEqual(self.probe("b" * 40)["status"], "FAIL")

    def test_comment_mismatch(self):
        self.assertEqual(self.probe(comment="b" * 40)["status"], "FAIL")

    def test_missing_stamp(self):
        self.assertEqual(self.probe(None)["stamp"], "absent")

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            self.probe(duplicate=True)

    def test_empty_label(self):
        with self.assertRaises(ValueError):
            self.probe(empty=True)

    def test_link_instead_of_label(self):
        with self.assertRaises(ValueError):
            self.probe(link=True)

    def test_contradictory_contract(self):
        with self.assertRaises(ValueError):
            check_zip(io.BytesIO(), self.oid, dict(CONTRACT, optional=[LABEL]))

    def test_prefix(self):
        self.assertEqual(self.probe(prefix="drop/")["status"], "FAIL")
        self.assertEqual(self.probe(prefix="drop/", expect_prefix="drop/")["status"], "PASS")

    def test_short_id(self):
        with self.assertRaises(ValueError):
            check_zip(io.BytesIO(), "abcdef1", CONTRACT)

    def test_truncated_zip(self):
        with self.assertRaises(zipfile.BadZipFile):
            check_zip(io.BytesIO(b"PK"), self.oid, CONTRACT)

    def check_cli(self, contract_text, *, prefix="", expected="UNKNOWN"):
        """Run the shipped CLI against a valid synthetic ZIP and a separate contract."""
        with tempfile.TemporaryDirectory() as temp:
            package = Path(temp, "parcel.zip")
            rules = Path(temp, "contract.json")
            rules.write_text(contract_text, encoding="utf8")
            with zipfile.ZipFile(package, "w") as archive:
                for path in CONTRACT["required"]:
                    archive.writestr(prefix + path, FILES[path])
                archive.writestr(prefix + "REVISION", self.oid)
                archive.comment = self.oid.encode()
            result = subprocess.run(
                [sys.executable, "-B", Path(__file__).with_name("gate.py"), package,
                 "--expect", self.oid, "--contract", rules, "--prefix", prefix],
                capture_output=True, timeout=15,
            )
        self.assertEqual(result.returncode, 0 if expected == "PASS" else 2, result.stdout)
        self.assertEqual(json.loads(result.stdout)["status"], expected)
        self.assertFalse(result.stderr)

    def test_cli_valid_contract(self):
        self.check_cli(json.dumps(CONTRACT), prefix="drop/", expected="PASS")

    def test_cli_drive_member(self):
        for path in ("C:" + "/file.txt", "z:file.txt"):
            with self.subTest(path=path):
                self.check_cli(json.dumps(dict(CONTRACT, optional=[path])))

    def test_cli_drive_prefix(self):
        self.check_cli(json.dumps(CONTRACT), prefix="D:" + "/drop/")

    def test_cli_repeated_key(self):
        for key in ("required", r"\u0072equired"):
            with self.subTest(key=key):
                # A last-write-wins parser would silently drop the first required file.
                self.check_cli('{"' + key + '":["invoice.txt"],' + json.dumps(CONTRACT)[1:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--self-test", action="store_true", help="also run independent controls")
    action.add_argument("--write", type=Path, help="save observations to a new file")
    action.add_argument("--samples", type=Path, help="save the five ZIPs to a new directory")
    args = parser.parse_args()
    if args.samples:
        args.samples.mkdir()
    result = measure(args.samples)
    text = (json.dumps(result, indent=2) + "\n").encode()
    if args.write:
        with args.write.open("xb") as out:
            out.write(text)
    elif args.self_test:
        for row in result["cases"]:
            print(row["id"], "source", row["source_test"], "package", row["result"]["status"])
        tests = unittest.defaultTestLoader.loadTestsFromTestCase(Controls)
        if not unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(tests).wasSuccessful():
            return 1
    else:
        sys.stdout.buffer.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
