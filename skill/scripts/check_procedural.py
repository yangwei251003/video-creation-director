"""Bind a code-only film, source files and review evidence to actual frame analysis."""

import json, argparse, hashlib
from pathlib import Path


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def evaluate(audit, record):
    a = json.loads(audit.read_text(encoding="utf-8-sig"))
    rec = json.loads(record.read_text(encoding="utf-8-sig"))
    gaps = []
    files = [audit, record]
    if a.get("status") not in ("SCREENED_ONLY", "INSPECT") or a.get("errors"):
        gaps.append("technical screening incomplete")
    if a.get("frames", 0) < 2 or a.get("fingerprinted_frames") != a["frames"]:
        gaps.append("missing decoded frames")
    inputs = a.get("inputs", [])
    if len(inputs) < 2:
        gaps.append("missing media or trace")
    for i in inputs:
        p = Path(i["file"])
        files.append(p)
        if sha(p) != i["sha256"]:
            gaps.append("stale " + p.name)
    if len(inputs) >= 2:
        trace = json.loads(Path(inputs[1]["file"]).read_text(encoding="utf8"))
        if (
            trace.get("kind") != "procedural"
            or trace.get("movie_sha256") != inputs[0]["sha256"]
            or trace.get("frames") != a.get("frames")
        ):
            gaps.append("trace mismatch")
    if rec.get("external_visual_clips") is not False:
        gaps.append("external media requires separate source audit")
    if rec.get("full_visual_review") is not True or not rec.get("observation"):
        gaps.append("full visual review")
    if not rec.get("sources"):
        gaps.append("no source records")
    for row in rec.get("sources", []):
        p = record.parent / row["file"]
        files.append(p)
        if sha(p) != row.get("sha256"):
            gaps.append("source hash mismatch")
    if rec.get("audit_sha256") != sha(audit):
        gaps.append("review does not match audit")
    for n, flag in enumerate(a.get("flags", [])):
        if not rec.get("resolved", {}).get(str(n)):
            gaps.append("unresolved flag " + str(n))
    if not rec.get("evidence"):
        gaps.append("missing viewing notes")
    else:
        files.append(record.parent / rec["evidence"])
    return {
        "status": "UNVERIFIED" if gaps else "PASS_RECORD_ONLY",
        "unverified": gaps,
        "kind": "procedural",
        "timeline_audited": not gaps,
        "fingerprinted_frames": a.get("fingerprinted_frames", 0),
        "inputs": [{"file": str(p.resolve()), "sha256": sha(p)} for p in files],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("audit", type=Path)
    p.add_argument("record", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        r = evaluate(args.audit, args.record)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        r = {"status": "INVALID", "error": str(exc)}
    args.out.write_text(json.dumps(r, indent=2), encoding="utf8")
    print(r["status"])
    return 0 if r["status"] == "PASS_RECORD_ONLY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
