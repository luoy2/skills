"""Pair a same-day return visit with the original evidence after a release change."""

from __future__ import annotations

from copy import copy
from datetime import datetime
import math

import delivery
import render_operator_report as table
from labels import labels
from render_operator_report import read, text


def _child(root, value):
    p = (root / value).resolve()
    if not p.is_relative_to(root) or p.suffix != ".json":
        raise ValueError("Repeat inputs must be local JSON inside the repeat folder")
    return p


def _new_visit(args):
    plan = read(args.repeat)
    n = plan["rows"]
    if args.kind != "regression" or type(n) is not int or not 0 < n < args.rows:
        raise ValueError("Give the total row count and the separate paired return count")
    first, second = copy(args), copy(args)
    first.rows, second.rows = args.rows - n, n
    second.run_id = text(plan["run_id"], "repeat run")
    root = args.repeat.resolve().parent
    for field in ("scope", "candidate", "view"):
        setattr(second, field, _child(root, plan[field]))
    second.evidence_root = None
    old, new = read(first.scope), read(second.scope)
    if (second.run_id == first.run_id or new["run"]["version"] == old["run"]["version"]
            or plan.get("previous_scope_sha256") != delivery.file_hash(first.scope)
            or plan.get("scope_sha256") != delivery.file_hash(second.scope)
            or new["operators"] != old["operators"]):
        raise ValueError("Bind the new release to the original scope and the same operators")
    base = {c["id"]: c for c in old["cases"]}
    repeated = {c["id"] for c in new["cases"]}
    if not repeated or any(c != base.get(c["id"]) for c in new["cases"]):
        raise ValueError("Repeat the same cases in the same environment and mode")
    return first, second, repeated


def _sources(a, b):
    """A new login, new footage and a later start for both people."""
    for field in ("session", "sha256"):
        if {f[field] for f in a} & {f[field] for f in b}:
            raise ValueError("Do not reuse an earlier film or browser session in a return visit")

    def starts(group):
        return [datetime.fromisoformat(f["started_at"].replace("Z", "+00:00")) for f in group]

    if min(starts(b)) <= max(starts(a)):
        raise ValueError("A repeat must start after the original recordings started")


def join(args):
    first, second, repeated = _new_visit(args)
    pinned = {f: delivery.file_hash(f) for a in (first, second) for f in (a.scope, a.candidate, a.view)}
    a, b = read(first.candidate), read(second.candidate)
    left, lc = delivery.check_run(first, continuing=True)
    right, rc = delivery.check_run(second)
    _sources(a["films"], b["films"])
    if left["lang"] != right["lang"]:
        raise ValueError("Both tables need the same language")
    # A switch is a timestamp in an original recording, never a new name for that recording.
    root = (first.evidence_root or first.candidate.parent).resolve()

    def film_path(item):
        return table.resolve_asset(item["recording"], root, table.FORMATS)

    changes = {}
    for film in a["films"]:
        if "release_change" in film:
            change = film["release_change"]
            at = change["at"]
            if (film["mode"] != "online" or change["version"] != right["run"]["version"]
                    or type(at) not in (int, float) or not math.isfinite(at) or at <= 0):
                raise ValueError("Expected the recorded transition to the return release")
            changes[film_path(film)] = at
    recordings = {r["id"]: film_path(r) for r in read(first.view)["rows"]}
    words = labels(left["lang"])
    sources, cuts, rows, subjects = {}, {}, [], []
    for stage, report, videos in [("initial_visit", left, lc), ("return_visit", right, rc)]:
        for key, video in videos.items():
            cuts[stage + "-" + key] = video
        for row in report["rows"]:
            case = row["cases"][0]
            if case not in subjects:
                subjects.append(case)
            label = stage
            version = report["run"]["version"]
            if stage == "initial_visit":
                at = changes.get(recordings[row["key"]])
                if at is not None:
                    if at >= row["length"] or row["start"] < at < row["end"]:
                        raise ValueError("A clip cannot straddle a release change")
                    if row["start"] >= at:
                        if case not in repeated:
                            raise ValueError("Both operators must repeat the affected step")
                        label, version = "after_switch", right["run"]["version"]
            kind = label + "-" + row["kind"]
            source = words["online"] if row["mode"] == "online" else report["sources"][row["kind"]]
            sources[kind] = words[label] + words["apart"] + source
            rows.append(dict(row, key=stage + "-" + row["key"], kind=kind, clip=stage + "-" + row["clip"],
                             run_id=report["run"]["id"], version=version))
    rank = {case: n for n, case in enumerate(subjects)}
    rows.sort(key=lambda r: rank[r["cases"][0]])
    for n, row in enumerate(rows, 1):
        row["num"] = n
    left["details"][1][0] = words["initial_visit"]
    left["details"][2:2] = [[words["return_visit"], right["run"]["version"]],
                             [words["return_id"], right["run"]["id"]]]
    left.update(rows=rows, sources=sources, repeat=right["run"])
    if any(delivery.file_hash(f) != h for f, h in pinned.items()):
        raise ValueError("Return inputs changed during publication")
    return left, cuts
