"""Bind same-day paired returns to the original evidence."""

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
    second = copy(args)
    second.rows = n
    second.run_id = text(plan["run_id"], "repeat run")
    root = args.repeat.resolve().parent
    for field in ("scope", "candidate", "view"):
        setattr(second, field, _child(root, plan[field]))
    second.evidence_root = None
    old, new = read(args.scope), read(second.scope)
    if (second.run_id == args.run_id
            or plan.get("previous_scope_sha256") != delivery.file_hash(args.scope)
            or plan.get("scope_sha256") != delivery.file_hash(second.scope)
            or new["operators"] != old["operators"]):
        raise ValueError("Bind the return to the original scope and the same operators")
    base = {c["id"]: c for c in old["cases"]}
    repeated = {c["id"] for c in new["cases"]}
    if not repeated or any(c != base.get(c["id"]) for c in new["cases"]):
        raise ValueError("Repeat the same cases in the same environment and mode")
    return second, repeated


def _sources(a, b):
    """A new login, new footage and a later start for both people."""
    for field in ("session", "sha256"):
        if {f[field] for f in a} & {f[field] for f in b}:
            raise ValueError("Do not reuse an earlier film or browser session in a return visit")

    def starts(group):
        return [datetime.fromisoformat(f["started_at"].replace("Z", "+00:00")) for f in group]

    if min(starts(b)) <= max(starts(a)):
        raise ValueError("A repeat must start after the original recordings started")


def _transitions(args, films, expected=None):
    """Map observed deployment boundaries to the original media, even for path aliases."""
    root = (args.evidence_root or args.candidate.parent).resolve()

    def film_path(item):
        return table.resolve_asset(item["recording"], root, table.FORMATS)

    changes = {}
    for film in films:
        if "release_changes" not in film:
            continue
        events = film["release_changes"]
        if not isinstance(events, list) or not events or film["mode"] != "online":
            raise ValueError("Record the observed release boundaries of an online film")
        timeline = []
        previous, active = 0, film["version"]
        for change in events:
            at, version = change["at"], text(change["version"], "replacement version")
            if (version == active or version != change["version"]
                    or (expected is not None and version != expected)
                    or type(at) not in (int, float) or not math.isfinite(at) or at <= previous):
                raise ValueError("Expected successive times for the replacement releases")
            timeline.append((at, version))
            previous, active = at, version
        changes[film_path(film)] = timeline
    return {r["id"]: changes.get(film_path(r), []) for r in read(args.view)["rows"]}


def _clip_version(row, original, events):
    version = original
    for at, replacement in events:
        if at >= row["length"] or row["start"] < at < row["end"]:
            raise ValueError("A clip cannot straddle a release change")
        if row["start"] >= at:
            version = replacement
    return version


def _visits(args, plans):
    """Every return binds to the same original assignment, with its own count."""
    first = copy(args)
    visits, repeated, ids = [first], set(), {args.run_id}
    for path in plans:
        request = copy(args)
        request.repeat = path
        visit, subset = _new_visit(request)
        if visit.run_id in ids:
            raise ValueError("Give each return its own run ID")
        first.rows -= visit.rows
        if first.rows <= 0:
            raise ValueError("Expected rows from the first visit and each return")
        ids.add(visit.run_id)
        repeated.update(subset)
        visits.append(visit)
    return visits, repeated


def join(args):
    plans = args.repeat if isinstance(args.repeat, list) else [args.repeat]
    if not plans:
        raise ValueError("Expected a paired return visit")
    pinned = {p: delivery.file_hash(p) for p in plans}
    visits, repeated = _visits(args, plans)
    for visit in visits:
        for path in visit.scope, visit.candidate, visit.view:
            pinned[path] = delivery.file_hash(path)
    expected = read(visits[1].scope)["run"]["version"]
    all_films, returns, subjects = [], [], []
    required, paired = set(), set()
    sources, order, cuts, rows, tags = {}, {}, {}, [], {}

    def tag(version):
        return tags.setdefault(version, f"V{len(tags) + 1}")

    for index, visit in enumerate(visits):
        films = read(visit.candidate)["films"]
        if index:
            _sources(all_films, films)
        all_films.extend(films)
        data, videos = delivery.check_run(visit, continuing=True)
        if not index:
            left = data
            words = labels(data["lang"])
        elif left["lang"] != data["lang"]:
            raise ValueError("All tables need the same language")
        else:
            returns.append(data["run"])
        events = _transitions(visit, films, None if index else expected)
        base = data["run"]["version"]
        tag(base)
        for timeline in events.values():
            for _, version in timeline:
                tag(version)

        stage = "return_visit" if index else "initial_visit"
        prefix = stage + (str(index) if index > 1 else "") + "-"
        suffix = f" {index}" if len(visits) > 2 and index else ""
        for key, video in videos.items():
            cuts[prefix + key] = video
        observed = {}
        for row in data["rows"]:
            case = row["cases"][0]
            if case not in subjects:
                subjects.append(case)
            label = stage
            version = _clip_version(row, base, events[row["key"]])
            if version != base:
                if case not in repeated:
                    raise ValueError("Both operators must repeat the affected step")
                label = "return_switch" if index else "after_switch"
                required.add((case, version))
            if index:
                observed.setdefault((case, version), set()).add(row["operator"])
            source = tags[version] if row["mode"] == "online" else data["sources"][row["kind"]]
            kind = prefix + tags[version] + "-" + row["kind"]
            sources[kind] = words[label] + suffix + words["apart"] + source
            order[kind] = (index, int(tags[version][1:]))
            rows.append(dict(row, key=prefix + row["key"], kind=kind, clip=prefix + row["clip"],
                             run_id=data["run"]["id"], version=version))
        # Never assemble a pair from lone observations on different visits.
        paired.update(k for k, operators in observed.items() if len(operators) == 2)

    if not required <= paired:
        raise ValueError("A switch needs both return observations on that release")
    rank = {case: n for n, case in enumerate(subjects)}
    rows.sort(key=lambda r: rank[r["cases"][0]])
    for n, row in enumerate(rows, 1):
        row["num"] = n
    about = [[words["return_id"] + (f" {n}" if len(returns) > 1 else ""), r["id"]]
             for n, r in enumerate(returns, 1)]
    left["details"][1:2] = about + [[t, v] for v, t in tags.items()]
    left.update(rows=rows, sources={k: sources[k] for k in sorted(sources, key=order.get)},
                repeat=returns[0])
    if len(returns) > 1:
        left["repeats"] = returns
    if any(delivery.file_hash(f) != h for f, h in pinned.items()):
        raise ValueError("Return inputs changed during publication")
    return left, cuts
