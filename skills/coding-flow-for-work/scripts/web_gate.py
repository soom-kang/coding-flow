"""Bind Gemini Web reviews and frontend patches to immutable local inputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def publish(path, data):
    # Fully write the file before the no-clobber link becomes visible.
    with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(data)
        temp.flush()
        try:
            os.link(temp.name, path)
            return True
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError(f"Conflicting content at {path.name}")
            return False


def prepare(args):
    if not re.fullmatch(r"[0-9a-f]{64}", args.snapshot):
        raise ValueError("Expected lowercase SHA-256")
    packet = args.packet.read_text(encoding="utf-8").strip()
    if not packet:
        raise ValueError("Empty packet")
    meta = dict(run=args.run, stage=args.stage, snapshot=args.snapshot,
                packet_sha256=digest(packet.encode()))
    review_id = "GW-" + digest(encoded(meta))[:24]
    result_format = (
        "Give READY on its own line, then one fenced diff block containing a unified diff, "
        "or give INSUFFICIENT_EVIDENCE and the specific missing information.\n"
        if args.stage == "frontend" else
        "Give PASS, FIX_REQUIRED or INSUFFICIENT_EVIDENCE, then specific reasons or checks.\n"
    )
    request = (f"Review ID {review_id}\nSnapshot {args.snapshot}\n"
               f"Stage {args.stage}\n\n{packet}\n\n"
               "Begin your final reply with the Review ID and Snapshot exactly as given. "
               + result_format)
    directory = args.evidence / "gemini-web" / review_id
    directory.mkdir(parents=True, exist_ok=True)
    publish(directory / "request.txt", request.encode())
    publish(directory / "request.json", encoded(dict(meta, review_id=review_id,
                                                    request_sha256=digest(request.encode()))))
    return directory


def read_request(directory):
    meta = json.loads((directory / "request.json").read_bytes())
    if digest((directory / "request.txt").read_bytes()) != meta["request_sha256"]:
        raise ValueError("Request changed after preparation")
    return meta


def claim(directory):
    meta = read_request(directory)
    if not publish(directory / "claimed.json", encoded({"review_id": meta["review_id"]})):
        raise ValueError("Already claimed; reconcile the original browser submission")
    return directory / "claimed.json"


def parse_frontend(reply):
    verdicts = re.findall(r"^(?:Verdict:\s*)?(READY|INSUFFICIENT_EVIDENCE)[ \t]*$",
                          reply, flags=re.MULTILINE)
    fence = chr(96) * 3
    patches = re.findall(rf"^{fence}(?:diff|patch)[ \t]*\n(.*?)\n{fence}[ \t]*$",
                         reply, flags=re.MULTILINE | re.DOTALL)
    if verdicts == ["READY"] and len(patches) == 1:
        patch = patches[0]
        if re.search(r"^--- .+\n\+\+\+ .+\n@@ ", patch, flags=re.MULTILINE):
            return dict(verdict="READY", patch=patch + "\n")
    if verdicts == ["INSUFFICIENT_EVIDENCE"] and not patches:
        details = re.sub(
            r"^(?:Review ID .*|Snapshot .*|(?:Verdict:\s*)?INSUFFICIENT_EVIDENCE)$",
            "", reply, flags=re.MULTILINE,
        )
        if any(char.isalpha() for char in details):
            return dict(verdict="INSUFFICIENT_EVIDENCE")
    raise ValueError("Expected READY with one unified diff or INSUFFICIENT_EVIDENCE with reasons")


def parse_review(meta, reply):
    verdicts = set(re.findall(r"\b(?:PASS|FIX_REQUIRED|INSUFFICIENT_EVIDENCE)\b", reply))
    if len(verdicts) != 1:
        raise ValueError("Expected one unambiguous verdict")
    verdict = verdicts.pop()
    details = reply.replace(meta["review_id"], "").replace(meta["snapshot"], "")
    details = re.sub(r"\b(?:Review ID|Snapshot|Verdict|" + verdict + r")\b", "", details,
                     flags=re.IGNORECASE)
    if not any(char.isalpha() for char in details):
        raise ValueError("Reply contains no review reasoning or checks")
    return dict(verdict=verdict)


def record(args):
    meta = read_request(args.directory)
    if not (args.directory / "claimed.json").is_file():
        raise ValueError("Claim the request before submitting")
    url = urlsplit(args.url)
    if (url.scheme != "https" or url.netloc != "gemini.google.com"
            or not re.fullmatch(r"/(?:u/[0-9]+/)?app/[A-Za-z0-9_-]+/?", url.path)
            or url.query or url.fragment):
        raise ValueError("Expected an individual Gemini conversation URL")
    conversation = url.path.rstrip("/").rsplit("/", 1)[-1]
    for path in args.directory.parent.glob("GW-*/receipt.json"):
        if path.parent == args.directory:
            continue
        prior = json.loads(path.read_bytes())
        prior_chat = urlsplit(prior["url"]).path.rstrip("/").rsplit("/", 1)[-1]
        if prior_chat == conversation:
            raise ValueError("A different review already used this conversation")
    reply = args.reply.read_text(encoding="utf-8").strip()
    if meta["review_id"] not in reply or meta["snapshot"] not in reply:
        raise ValueError("Reply lacks the expected review ID or snapshot")
    if not args.mode.strip():
        raise ValueError("Expected the observed UI mode")
    outcome = parse_frontend(reply) if meta["stage"] == "frontend" else parse_review(meta, reply)
    receipt = dict(meta, url=args.url, mode=args.mode, reply=reply, **outcome)
    path = args.directory / "receipt.json"
    publish(path, encoded(receipt))
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    p = commands.add_parser("prepare")
    p.add_argument("evidence", type=Path)
    p.add_argument("run")
    p.add_argument("stage", choices=("design", "frontend", "code"))
    p.add_argument("snapshot")
    p.add_argument("packet", type=Path)
    c = commands.add_parser("claim")
    c.add_argument("directory", type=Path)
    r = commands.add_parser("record")
    r.add_argument("directory", type=Path)
    r.add_argument("reply", type=Path)
    r.add_argument("url")
    r.add_argument("mode")
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            result = prepare(args)
        elif args.action == "claim":
            result = claim(args.directory)
        else:
            result = record(args)
        print(result.resolve())
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
