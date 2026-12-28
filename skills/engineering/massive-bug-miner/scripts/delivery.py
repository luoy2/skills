"""Bind reviewed evidence to one frozen run. The coordinator keeps this input private."""

from __future__ import annotations

from datetime import date, datetime
import hashlib
from pathlib import Path

import render_operator_report as table
from labels import labels

MODES = {"online": "online", "replay": "replay_mode", "fixture": "fixture"}


def file_hash(path):
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def identity(run, args):
    if not isinstance(run, dict) or set(run) != {"id", "date", "environment", "version"}:
        raise ValueError("Give the run id, local date, environment and version")
    for key, value in run.items():
        if table.text(value, key) != value:
            raise ValueError(f"Unexpected space in {key}")
    if (date.fromisoformat(run["date"]).isoformat() != args.date or
            run["id"] != args.run_id or run["environment"] != args.environment):
        raise ValueError("Wrong run, date or environment for this delivery")


def check_movie_owners(films, root, operators, run):
    """Two labels on one session, file or byte-for-byte copy are not independent."""
    owners, movies = {}, {}
    for item in films:
        path = table.resolve_asset(item["recording"], root, table.FORMATS)
        if not path or path in movies:
            raise ValueError("Each film needs one safe, distinct recording")
        if item["operator"] not in operators or item["mode"] not in MODES:
            raise ValueError("Unknown operator or evidence mode")
        table.text(item["source"], "film source")
        stamp = datetime.fromisoformat(item["started_at"].replace("Z", "+00:00"))
        if (stamp.utcoffset() is None or stamp.date().isoformat() != run["date"]
                or item["run_id"] != run["id"] or item["version"] != run["version"]
                or item["mode"] == "online" and item["source"] != run["environment"]):
            raise ValueError("Film belongs to a different run, day, environment or version")
        session = table.text(item["session"], "isolated session")
        digest = file_hash(path)
        if digest != item["sha256"]:
            raise ValueError("Recording changed after sealing")
        for key in (("session", session), ("content", digest)):
            if owners.setdefault(key, item["operator"]) != item["operator"]:
                raise ValueError("Operators share a session or recording")
        movies[path] = item
    return movies


def evidence(args, scope, candidate, view):
    """Project coordinator observations onto the same inline player as an operator table."""
    run = scope["run"]
    identity(run, args)
    if (candidate["run"] != run or view["run"] != run or
            candidate["scope_sha256"] != file_hash(args.scope)):
        raise ValueError("Evidence does not match the frozen scope and run")
    paired = args.kind == "regression"
    operators = scope["operators"]
    if (not isinstance(operators, list) or not operators or
            len({table.text(a, "operator").casefold() for a in operators}) != len(operators)):
        raise ValueError("Use distinct anonymous operator labels")
    for actor in operators:
        if table.text(actor, "operator") != actor:
            raise ValueError("Operator name has surrounding spaces")
    if paired and len(operators) != 2:
        raise ValueError("A regression needs two independent operators")
    cases = table.unique(scope["cases"], "case")
    for case in cases.values():
        table.text(case["source"], "case source")
        if case["mode"] not in MODES:
            raise ValueError("Unknown planned evidence mode")
    raw = table.unique(candidate["frictions"], "finding")
    records = table.unique(view["rows"], "reviewed row")
    if len(records) != args.rows:
        raise ValueError("Wrong row count for this delivery")
    if paired and view.get("clean_checks"):
        raise ValueError("Use a filmed observation row for each operator and case")
    root = (args.evidence_root or args.candidate.parent).resolve()
    movies = check_movie_owners(candidate["films"], root, operators, run)
    observed, linked, projection = set(), set(), []
    by_key = {}

    def check(row, recording, case_ids):
        path = table.resolve_asset(recording, root, table.FORMATS)
        film = movies.get(path)
        if not film or any(row[k] != film[k] for k in ("operator", "source")):
            raise ValueError("Unsealed recording or wrong operator or source")
        for key in case_ids:
            if key not in cases or any(cases[key][k] != film[k] for k in ("source", "mode")):
                raise ValueError(f"Wrong source or evidence mode for {key}")
            observed.add((key, film["operator"]))
        return path, film

    for key, row in records.items():
        if paired:
            case = row["case"]
            path, film = check(row, row["recording"], [case])
            ids = row["findings"]
            if not isinstance(ids, list) or len(ids) != len(set(ids)):
                raise ValueError("List the original finding IDs once or give an empty list")
            for ref in ids:
                fact = raw[ref]
                if (ref in linked or table.resolve_asset(fact["recording"], root, table.FORMATS) != path
                        or not row["start"] <= fact["start_seconds"] < fact["end_seconds"] <= row["end"]):
                    raise ValueError(f"Wrong recording, repeated or uncovered finding {ref}")
                linked.add(ref)
            # Derive the task from the frozen goal. Observations are separate from raw findings.
            fields = dict(cases=[case], task=cases[case]["goal"],
                          headline=table.text(row["observation"], "observation"),
                          impact=table.text(row["result"], "result and limits"))
            row = dict(row, **fields)
            projection.append(row)
        else:
            fact = raw[key]
            _, film = check(row, fact["recording"], row["cases"])
            if not (fact["start_seconds"] < fact["end_seconds"]
                    and row.get("start", fact["start_seconds"]) < fact["end_seconds"]
                    and row.get("end", fact["end_seconds"]) > fact["start_seconds"]):
                raise ValueError(f"Clip misses the recorded event {key}")
        by_key[key] = film
    if paired:
        if linked != raw.keys():
            raise ValueError("Every sealed finding needs an observation and clip")
        expected = {(case, actor) for case in cases for actor in operators}
        if observed != expected:
            raise ValueError(f"Missing independent observations: {sorted(expected - observed)}")
        candidate = {"frictions": projection}
        view = {**view, "rows": projection}
    else:
        for row in view.get("clean_checks", []):
            check(row, row["recording"], [row["id"]])
    report, intervals, _, _ = table.prepare(args, (scope, candidate, view))
    words = labels(report["lang"])
    report.update(run=run, inlineOnly=True, badge=run["environment"], round=run["date"])
    report["details"][:0] = [[words["run_id"], run["id"]], [words["version"], run["version"]]]
    if paired:
        report["regression"] = True
    kinds = {}
    report["sources"] = {}
    for row in report["rows"]:
        key = row["key"]
        film = by_key[key]
        mode = film["mode"]
        label = film["source"] + " · " + words[MODES[mode]]
        kind = kinds.setdefault(label, "s" + str(len(kinds) + 1))
        report["sources"][kind] = label
        # Keep links and local directory names out of portable reports.
        row.update(kind=kind, mode=mode, full=film["sha256"][:16] + Path(film["recording"]).suffix,
                   shots=[], cases=[records[key]["case"]] if paired else records[key]["cases"])
        if paired:
            row["findings"] = records[key]["findings"]
    return report, intervals


def check_run(args, *, continuing=False):
    scope = table.read(args.scope)
    candidate = table.read(args.candidate)
    view = table.read(args.view)
    if not continuing and any("release_changes" in f for f in candidate["films"]):
        raise ValueError("A release change needs a separately verified paired return visit")
    report, intervals = evidence(args, scope, candidate, view)
    clips = table.pack(intervals, args.crop_top)
    # Film replacement during review must not move the seal onto a different capture.
    root = (args.evidence_root or args.candidate.parent).resolve()
    check_movie_owners(candidate["films"], root, scope["operators"], scope["run"])
    return report, clips
