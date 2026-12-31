"""Repeat the restore drills, then verify their Knolo images and MCP receipts.

Adapted from windyovo/knolo-slot-lab under Apache-2.0. See NOTICE.
"""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from decision import consult

HERE = Path(__file__).resolve().parent
MODULES = HERE / "node_modules/@knolo"
CLI = MODULES / "cli/bin/knolo.mjs"
BOX = MODULES / "box/bin/knolo-box.mjs"
MCP = MODULES / "mcp/bin/knolo-mcp.mjs"
DRILLS = ("sqlite", "git", "browser")


def check(condition, msg):
    if not condition:
        raise ValueError(msg)


def save(path, obj):
    path.write_bytes((json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode())


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repeat_lab(project, temp):
    """The published capture must agree with a new experiment before any query."""
    capture = temp / "repeat.json"
    subprocess.run([sys.executable, "-B", "-X", "utf8", project / "lab.py",
                    "--write", capture], cwd=project, timeout=120, check=True)
    measured = load(capture)
    expected = load(project / "evidence/measured.json")
    check(isinstance(measured, dict) and
          json.dumps(measured, sort_keys=True) == json.dumps(expected, sort_keys=True),
          f"{project.name}: experiment differs from evidence/measured.json")
    print("PASS", project.name, "fresh measurements match the published capture")
    questions = load(project / "queries.json")
    check(isinstance(questions, dict) and questions and
          all(re.fullmatch(r"[A-Za-z0-9_-]+", name) and isinstance(q, str) and q.strip()
              for name, q in questions.items()), "Expected named, non-empty queries")
    check(set(questions) == {p.stem for p in (project / "cards").glob("*.md")},
          "Every card needs its own query")
    ordered = consult(project.name, measured, questions.copy())
    check(isinstance(ordered, dict) and ordered == questions,
          "Consultation must visit all original questions")
    return ordered


def extra_digests(project, output):
    rules = {"sqlite": "routes.json", "git": "contract.json", "browser": "probe.js"}[project.name]
    return {
        "measurementsSha256": digest(project / "evidence/measured.json"),
        "queriesSha256": digest(project / "queries.json"),
        "rulesSha256": digest(project / rules),
        "policySha256": digest(output / "policy.json"),
    }


def run(*args):
    result = subprocess.run(["node", *args], text=True, encoding="utf8",
                            capture_output=True, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return json.loads(result.stdout)


def build(project, questions, temp, output):
    # Explicit files only. Do not scan the reviewer's home or load chat history.
    output.mkdir(exist_ok=False)
    source = temp / "cards"
    source.mkdir()
    for name in questions:
        card = project / "cards" / (name + ".md")
        check(card.is_file() and not card.is_symlink(), "Expected a regular source card")
        shutil.copyfile(card, source / card.name)
    config = temp / "box.json"
    local = temp / "box"
    save(config, {"output":str(local), "grokHome":str(temp), "agents":["box"],
                  "scopes":{kind:{"roots":[str(source)] if kind=="files" else []}
                            for kind in ("files", "skills", "memory", "transcripts")}})
    run(BOX, "build", "--config", config)
    report = run(BOX, "export", "--config", config, "--scope", "files",
                 "--out", temp / "export", "--license", "Apache-2.0")
    check(report["ok"] and not report["overrides"], "Export checks failed")
    shutil.copyfile(temp / "export/files.v5", output / "files.v5")
    shutil.copyfile(local / "policy.json", output / "policy.json")
    pin = load(local / "pins.json")["scopes"]["files"]
    save(output / "pin.json", {**pin, **extra_digests(project, output)})


@contextlib.contextmanager
def server(config):
    p = subprocess.Popen(["node", MCP, "--config", config], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True, encoding="utf8")
    counter = 0

    def rpc(method, params, notify=False):
        nonlocal counter
        counter += 1
        request = {"jsonrpc":"2.0", "method":method, "params":params}
        if not notify:
            request["id"] = counter
        p.stdin.write(json.dumps(request) + "\n")
        p.stdin.flush()
        if notify:
            return
        for line in p.stdout:
            msg = json.loads(line)
            if msg.get("id") == counter:
                check("result" in msg and not msg["result"].get("isError"), msg)
                return msg["result"]
        raise RuntimeError("No response from MCP")

    def call(name, **kwargs):
        return rpc("tools/call", {"name":name,"arguments":kwargs})["structuredContent"]

    try:
        rpc("initialize", {"protocolVersion":"2025-11-25", "capabilities":{},
                           "clientInfo":{"name":"restore-drills","version":"1.0.0"}})
        rpc("notifications/initialized", {}, notify=True)
        yield call
    finally:
        p.stdin.close()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        p.stdout.close()


def replay(project, questions, temp, output, generate):
    pack, policy = output/"files.v5", output/"policy.json"
    pin = load(output / "pin.json")
    check(digest(pack) == pin["sha256"], "Image bytes differ")
    for field, value in extra_digests(project, output).items():
        check(pin[field] == value, f"Digest mismatch: {field}")
    check(run(CLI, "verify", pack)["stateRoot"] == pin["stateRoot"], "Wrong V5 root")
    config = temp/"read.json"
    save(config, {"agentId":"box", "auditDir":str(temp/"audit"),
         "mounts":[{"id":"files","path":str(pack),"policyPath":str(policy),
                    "principal":"box:reader","agents":["box"],
                    "sha256":pin["sha256"],"stateRoot":pin["stateRoot"]}]})
    with server(config) as call:
        check(call("knolo_verify", imageId="files")["results"][0]["valid"], "Invalid mount")
        for name, question in questions.items():
            hits = call("knolo_search", query=question, limit=1)["hits"]
            check(len(hits) == 1 and hits[0]["match"] == "all", "No exact hit: " + question)
            hit = hits[0]
            check(hit["stateRoot"] == pin["stateRoot"], "Hit belongs to another image")
            ref = {k:hit[k] for k in ("imageId","objectId","stateRoot")}
            obj = call("knolo_get", **ref)
            source = (project/"cards"/(name+".md")).read_text("utf8").strip()
            check(obj["content"].startswith(f"source: cards/{name}.md\n") and
                  obj["content"].split("\n\n", 1)[1].strip()==source, "Evidence mismatch: "+name)
            # Fresh searches have fresh receipt IDs. The allowed object must still match.
            bundle = output / (name + ".receipt.json")
            if generate:
                run(CLI, "receipt", "export", hit["receiptId"], "--config", config,
                    "--policy", policy, "--out", bundle)
            verify = run(CLI, "receipt", "verify", bundle, "--pack", pack)
            cite = run(CLI, "receipt", "cite", bundle, "--pack", pack)
            check(verify["ok"] and verify["decision"]=="allow" and
                  verify["integrity"]=="record-and-replay" and
                  verify["byteSha256"] == pin["sha256"] and
                  verify["stateRoot"] == pin["stateRoot"] and
                  verify["principal"] == "box:reader", name)
            check(cite["bundleSha256"] == "sha256-"+digest(bundle) and
                  cite["pack"]["byteSha256"] == pin["sha256"] and
                  cite["pack"]["stateRoot"] == pin["stateRoot"], "Citation mismatch")
            recorded = load(bundle)["receipt"]
            check(recorded["query"] == question and
                  [i["objectId"] for i in recorded["returned"]] == [hit["objectId"]]
                  and recorded["queryResult"]["resultRoot"] == hit["resultRoot"], "Replay drift: "+name)
            result = dict(query=question, source=f"cards/{name}.md", object=hit["objectId"],
                          verify=verify, cite=cite)
            proof = output / (name + ".proof.json")
            if generate:
                save(proof, result)
            check(load(proof) == result, "Stored proof differs from current CLI output")
            print("PASS", name, verify["receiptId"], hit["match"], verify["integrity"])
        check(not call("knolo_search", query="frobnicator", limit=1)["hits"], "Unexpected hit")
    # Test a modified receipt copy, never the shipped original.
    sample = load(output / (next(iter(questions)) + ".receipt.json"))
    sample["receipt"]["returned"][0]["end"] += 1
    broken = temp / "modified.json"
    save(broken, sample)
    failed = subprocess.run(["node", CLI, "receipt", "verify", broken, "--pack", pack],
                            capture_output=True, timeout=30)
    check(failed.returncode != 0, "Modified evidence was accepted")
    print("PASS absent term and modified receipt both rejected")
    print("sha256", pin["sha256"])
    print("stateRoot", pin["stateRoot"])


def review(name, parent):
    project = HERE / name
    output = parent / name if parent else project / "proof"
    print("==", name, "==", flush=True)
    with tempfile.TemporaryDirectory() as work:
        temp = Path(work)
        os.environ.update(HOME=work, USERPROFILE=work, GROK_HOME=work,
                          XDG_CONFIG_HOME=work, GIT_CONFIG_NOSYSTEM="1",
                          GIT_TERMINAL_PROMPT="0")
        questions = repeat_lab(project, temp)
        if parent:
            build(project, questions, temp, output)
        replay(project, questions, temp, output, bool(parent))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drill", nargs="?", choices=DRILLS,
                        help="run one drill (default: the original two; browser requires an optional npm install)")
    parser.add_argument("--build", type=Path, help="export under a new parent, one folder per drill")
    args = parser.parse_args()
    parent = args.build.resolve() if args.build else None
    if parent:
        if parent.exists():
            parser.error("--build needs a new output directory")
        parent.mkdir(parents=True)
    for name in ([args.drill] if args.drill else DRILLS[:2]):
        review(name, parent)


if __name__ == "__main__":
    main()
