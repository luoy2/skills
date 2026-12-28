#!/usr/bin/env python3
"""Publish a portable table only after every inline clip has played in an offline browser."""

from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile

from continuation import join
from delivery import check_run, file_hash, identity
from render_operator_report import read, save, write_report
from render_review import assemble, digest, read_filing, read_operator


def receipt_for(path):
    return path.with_suffix(".verified.json")


def investigation(args):
    original = args.operator.resolve()
    receipt = read(receipt_for(original))
    report, clips, sha = read_operator(original)
    identity(report["run"], args)
    if (original == args.output.resolve() or receipt["kind"] != "operator"
            or sha != receipt["sha256"] or len(report["rows"]) != args.rows):
        raise ValueError("Use a separate output and the exact verified operator edition")
    assemble(report, read(args.review), sha, *read_filing(args))
    return report, clips


def playback_plan(report, clips):
    """Bind every key to the bytes it must play, even if two rows share a clip."""
    hashes = {}
    for key, encoded in clips.items():
        movie = base64.b64decode(encoded, validate=True)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "1",
                        "-i", "pipe:0", "-map", "0:v:0", "-an", "-f", "null", "-"],
                       input=movie, check=True)
        hashes[key] = digest(movie)
    return [{**{k: row[k] for k in ("run_id", "version") if k in row},
             "key": row["key"], "mode": row["mode"], "operator": row["operator"],
             "cases": row["cases"], "clip_sha256": hashes[row["clip"]],
             "duration": row["end"] - row["start"], "focus": row["focus"] - row["start"]}
            for row in report["rows"]]


def publish(args):
    if args.output.is_symlink() or args.output.suffix.lower() != ".html":
        raise ValueError("Use a regular HTML output path")
    if args.rows < 0 or args.crop_top < 0 or args.crop_top % 2:
        raise ValueError("Invalid row count or header crop")
    if getattr(args, "repeat", None) and args.kind != "regression":
        raise ValueError("Only paired regressions can include a repeat")
    if args.kind == "investigation":
        if not args.operator or not args.review:
            raise ValueError("Supply --operator and --review")
        report, clips = investigation(args)
    else:
        if not all([args.scope, args.candidate, args.view]):
            raise ValueError("Supply --scope, --candidate and --view")
        report, clips = join(args) if getattr(args, "repeat", None) else check_run(args)
    target = args.output.resolve()
    if len(report["rows"]) != args.rows:
        raise ValueError("Unexpected row count")
    plan = playback_plan(report, clips)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".play-") as tmp:
        staged = Path(tmp) / "table.html"
        write_report(report, clips, staged)
        sha = file_hash(staged)
        command = ["node", str(Path(__file__).with_name("check_playback.cjs")), str(staged)]
        checked = subprocess.run(command, input=json.dumps({"rows": plan, "browser": args.browser}),
                                 text=True, stdout=subprocess.PIPE, check=True,
                                 timeout=60 + 20 * len(plan))
        result = json.loads(checked.stdout)
        if result["played"] != [row["key"] for row in plan] or file_hash(staged) != sha:
            raise ValueError("Browser did not play the exact staged table")
        receipt = {"kind": args.kind, "run": report["run"], "sha256": sha,
                   "rows": plan, "clips": len(clips), "browser": result["browser"]}
        if "repeat" in report:
            receipt["repeat"] = report["repeat"]
        if "repeats" in report:
            receipt["repeats"] = report["repeats"]
        # A mismatched sidecar never authenticates an older edition.
        save(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", receipt_for(target))
        os.replace(staged, target)
    print(f"{target} · {args.kind} · {len(plan)} rows verified · {len(clips)} embedded clips")
    return receipt


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--kind", choices=["operator", "investigation", "regression"], required=True)
    for name in ("run-id", "date", "environment"):
        ap.add_argument("--" + name, required=True)
    ap.add_argument("--rows", type=int, required=True, help="Expected rows from the sealed record")
    for name in ("scope", "candidate", "view", "output", "evidence-root",
                 "operator", "review", "receipts", "offer"):
        ap.add_argument("--" + name, type=Path, required=name == "output")
    ap.add_argument("--repeat", type=Path, action="append",
                    help="A paired return visit. Repeat in chronological order for later visits.")
    ap.add_argument("--crop-top", type=int, default=0)
    ap.add_argument("--browser", help="Chrome or Chromium executable path. Default: system Chrome")
    ap.set_defaults(title=None, brief=None, lang=None)
    try:
        publish(ap.parse_args())
    except (AttributeError, KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
