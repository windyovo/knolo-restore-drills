"""Check a ZIP against a local shipping contract. No extraction or project checkout."""

import argparse
import json
from pathlib import Path
import re
import stat
import zipfile
import zlib


DEFAULT = Path(__file__).with_name("contract.json")
LIMIT = 8 * 1024 * 1024
HASH = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def load_contract(path):
    def distinct_keys(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate JSON key in shipping contract")
        return fields

    return json.loads(path.read_bytes(), object_pairs_hook=distinct_keys)


def valid_path(name):
    return (isinstance(name, str) and "\\" not in name and "\x00" not in name
            and not re.search(r"(?:^|/)[A-Za-z]:", name)
            and all(p not in ("", ".", "..") for p in name.split("/")))


def validate(contract, expected, prefix):
    if not isinstance(expected, str) or not HASH.fullmatch(expected):
        raise ValueError("expected commit must be a full lowercase object ID")
    if prefix and (not prefix.endswith("/") or not valid_path(prefix[:-1])):
        raise ValueError("prefix must be a relative directory ending in /")
    if not isinstance(contract, dict) or set(contract) != {"required", "optional", "stamp"}:
        raise ValueError("expected required, optional and stamp fields")
    paths, optional = contract["required"], contract["optional"]
    if not isinstance(paths, list) or not paths or not isinstance(optional, list):
        raise ValueError("specify a nonempty required list and an optional list")
    names = paths + optional + [contract["stamp"]]
    if not all(map(valid_path, names)) or len(set(names)) != len(names):
        raise ValueError("use distinct relative paths in the contract")
    return names


def read_member(archive, item):
    # Git stores symlink targets as ordinary-looking bytes with a Unix mode.
    mode = stat.S_IFMT(item.external_attr >> 16)
    if item.is_dir() or mode not in (0, stat.S_IFREG):
        raise ValueError("expected a regular file")
    if item.file_size > LIMIT:
        raise ValueError("required member exceeds 8 MiB")
    with archive.open(item) as source:
        content = source.read(LIMIT + 1)
    if len(content) != item.file_size or not content:
        raise ValueError("empty or inconsistent required member")
    return content


def check_zip(source, expected, contract, prefix=""):
    names = validate(contract, expected, prefix)
    with zipfile.ZipFile(source) as archive:
        index = {}
        wanted = {prefix + name: name for name in names}
        for item in archive.infolist():
            if item.filename in wanted:
                name = wanted[item.filename]
                if name in index or item.orig_filename != item.filename:
                    raise ValueError("ambiguous ZIP member")
                index[name] = item
        missing = []
        for name in contract["required"]:
            if name in index:
                read_member(archive, index[name])
            else:
                missing.append(name)
        optional = [name for name in contract["optional"] if name not in index]
        stamp = "absent"
        if contract["stamp"] in index:
            data = read_member(archive, index[contract["stamp"]])
            if data in (expected.encode(), expected.encode() + b"\n"):
                stamp = "match"
            elif data in (b"$Format:%H$", b"$Format:%H$\n"):
                stamp = "literal"
            else:
                stamp = "mismatch"
        comment = "absent"
        if archive.comment:
            comment = "match" if archive.comment == expected.encode() else "mismatch"
        passed = not missing and stamp == comment == "match"
        return {"status": "PASS" if passed else "FAIL", "missing": missing,
                "optional_absent": optional, "stamp": stamp, "comment": comment}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zipfile", type=Path)
    parser.add_argument("--expect", required=True, help="independent full lowercase commit ID")
    parser.add_argument("--contract", type=Path, default=DEFAULT)
    parser.add_argument("--prefix", default="", help="optional archive prefix, e.g. drop/")
    args = parser.parse_args()
    try:
        contract = load_contract(args.contract)
        report = check_zip(args.zipfile, args.expect, contract, args.prefix)
    except (OSError, ValueError, EOFError, zipfile.BadZipFile, RuntimeError, zlib.error):
        print(json.dumps({"status": "UNKNOWN", "error": "Check ZIP readability and contract inputs."}))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
