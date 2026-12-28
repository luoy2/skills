#!/usr/bin/env python3
"""Pack an offline operator table after every scoped interaction has reviewed video."""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
import os
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import quote

from labels import LANGUAGES, labels, language

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "operator-table.html"
FORMATS = {".webm", ".mp4", ".mov", ".m4v", ".ogv"}
IMAGE_FORMATS = {".png", ".jpg", ".jpeg", ".webp"}
# These are workflow markers. A quoted product state (e.g. "Pending") can be an observation.
INCOMPLETE = re.compile(
    r"待(?:补测|补录|补验|核对|复测|验证|复现|确认|测试|取证)|缺录屏|尚未验证|需要补测|仍需补测|待办事项|等待补测|待重测|awaitingretest|needsretest|pendingretest|tobe(?:re)?tested|notyet(?:re)?tested|stilltotest|未核验|未补测",
    re.IGNORECASE,
)
INTERNAL = {
    "status",
    "kind",
    "next",
    "todo",
    "followup",
    "pending",
    "needs_retest",
    "unreviewed",
}


def read(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path else default


def text(value, field, optional=False):
    if not isinstance(value, str) or not optional and not value.strip():
        raise ValueError(f"Expected text for {field}")
    clean = "".join(
        c
        for c in unicodedata.normalize("NFKC", value)
        if not c.isspace() and unicodedata.category(c) != "Cf"
    )
    if INCOMPLETE.search(clean) or clean.casefold() in {
        "todo",
        "unreviewed",
        "missing",
        "pending",
        "tbd",
    }:
        raise ValueError(
            f"Unfinished work in {field}. Perform and review the interaction before rendering."
        )
    return value.strip()


def unique(items, name):
    if not isinstance(items, list):
        raise TypeError(f"Expected a list for {name}")
    result = {}
    for entry in items:
        if not isinstance(entry, dict):
            raise TypeError(f"Invalid {name} row")
        key = text(entry.get("id"), name + " ID")
        if key in result or key != entry["id"]:
            raise ValueError(f"Duplicate or invalid {name} ID {key}")
        result[key] = entry
    return result


def resolve_asset(value, root, allowed):
    if not value or not isinstance(value, str):
        return None
    src = Path(value)
    paths = [root / src]
    if not src.is_absolute() and src.parts and src.parts[0] == root.name:
        paths.append(root.parent / src)
    for f in paths:
        p = f.resolve()
        if root in p.parents and p.suffix.lower() in allowed and p.is_file():
            return p
    return None


def url(path, out):
    return quote(os.path.relpath(path, out.parent), safe="/-._~")


def probe(path):
    data = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_type,width,height,duration:format=duration",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    if not data.get("streams"):
        raise ValueError(f"No video stream in {path.name}")
    stream = data["streams"][0]
    length = float(stream.get("duration", data["format"].get("duration", 0)))
    width, height = stream["width"], stream["height"]
    if not math.isfinite(length) or min(length, width, height) <= 0:
        raise ValueError(f"Invalid video for {path.name}")
    return length, width, height


def encode(path, start, end, temp, mask_top, crop):
    # Only visual evidence is needed. Do not package unrelated system sound.
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-y",
        "-ss",
        str(start),
        "-i",
        str(path),
        "-t",
        str(round(end - start, 3)),
        "-map",
        "0:v:0",
        "-map_metadata",
        "-1",
        "-an",
        "-sn",
        "-dn",
    ]
    vf = ["pad=ceil(iw/2)*2:ceil(ih/2)*2"]
    if crop:
        x, y, width, height = crop
        if y < mask_top:
            raise ValueError("A custom crop must exclude the protected header")
        vf.insert(0, f"crop={width}:{height}:{x}:{y}")
    elif mask_top:
        vf.insert(0, f"crop=iw:ih-{mask_top}:0:{mask_top}")
    args += [
        "-vf",
        ",".join(vf),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "veryfast",
        "-crf",
        "17",
        "-threads",
        "3",
        "-g",
        "25",
        "-movflags",
        "+faststart",
        str(temp),
    ]
    subprocess.run(args, check=True)
    actual = probe(temp)[0]
    if abs(actual - (end - start)) > 0.25:
        raise ValueError(f"Unexpected clip duration {actual} for {path.name}")
    return base64.b64encode(temp.read_bytes()).decode("ascii")


def legacy_details(brief, words):
    fields = (
        "user_profile",
        "product_positioning",
        "competitor_baseline",
        "business_outcome",
        "environment",
        "time_budget",
    )
    return [[words[key], brief[key]] for key in fields if brief.get(key)]


def prepare(args, inputs=None):
    """Validate the whole frozen scope before encoding the first clip or touching the published file."""
    candidate = args.candidate.resolve()
    root = (args.evidence_root or candidate.parent).resolve()
    out = args.output.resolve()
    scope, ledger, view = inputs or (read(args.scope), read(candidate), read(args.view))
    if not isinstance(scope, dict) or not isinstance(view, dict):
        raise TypeError("Scope and view must be objects")
    required = unique(scope["cases"], "scope")
    if not required:
        raise ValueError("Empty scenario scope")
    for key, case in required.items():
        text(case["goal"], key + " goal")
        if "source" in case:
            text(case["source"], key + " source")
    raw = unique(ledger["frictions"] if isinstance(ledger, dict) else ledger, "finding")
    rows = unique(view["rows"], "view")
    if rows.keys() != raw.keys():
        raise ValueError("The view must account for every finding exactly once")
    if INTERNAL.intersection(view) or INTERNAL.intersection(scope):
        raise ValueError("Workflow state belongs in the internal work log")
    spoken = {"title": args.title or view.get("title", ""), "rows": [
        {"headline": entry.get("headline") or raw[key].get("user_words")} for key, entry in rows.items()]}
    chosen = language(getattr(args, "lang", None) or view.get("lang"), spoken)
    words = labels(chosen)
    details = view.get("details", legacy_details(read(args.brief, {}), words))
    if not isinstance(details, list) or not all(
        isinstance(p, list) and len(p) == 2 for p in details
    ):
        raise ValueError("Details must be pairs")
    title = text(args.title or view.get("title", words["default_title"]), "title")
    report = {
        k: text(view.get(k, ""), k, True)
        for k in ("round", "period", "badge", "subtitle")
    }
    report.update(
        lang=chosen,
        title=title,
        details=[[text(a, "label"), text(b, "about")] for a, b in details],
        rows=[],
        sources={},
    )
    videos, intervals, covered, sources = {}, [], set(), {}

    def check_case(key, source):
        if key not in required:
            raise ValueError(f"Unknown case {key}")
        if source != required[key].get("source", source):
            raise ValueError(
                f"Recording source for {key} does not match the planned environment"
            )
        covered.add(key)

    def evidence(key, entry, source_item):
        if (
            entry.get("reviewed") is not True
            or INTERNAL.intersection(entry)
            or INTERNAL.intersection(source_item)
        ):
            raise ValueError(f"{key} needs a completed interaction and a reviewed clip")
        source = text(entry.get("source"), key + " source")
        path = resolve_asset(source_item.get("recording"), root, FORMATS)
        if not path:
            raise ValueError(f"Missing or unsafe recording for {key}")
        if path not in videos:
            videos[path] = probe(path)
        length, width, height = videos[path]
        a = entry.get("start", source_item.get("start_seconds"))
        b = entry.get("end", source_item.get("end_seconds"))
        focus = entry.get("focus")
        if not all(
            type(t) in (float, int) and math.isfinite(t) for t in (a, b, focus)
        ) or not (0 <= a <= focus < min(b, length) and b <= length + 0.025):
            raise ValueError(f"Invalid recording times or missing keyframe for {key}")
        crop = entry.get("crop")
        if args.crop_top >= height or (
            crop is not None
            and (
                not isinstance(crop, list)
                or len(crop) != 4
                or not all(type(n) is int and n >= 0 and n % 2 == 0 for n in crop)
                or not all(crop[2:])
                or crop[0] + crop[2] > width
                or crop[1] + crop[3] > height
                or crop[1] < args.crop_top
            )
        ):
            raise ValueError(f"Unsafe or invalid crop for {key}")
        return source, path, a, min(b, length), focus, crop

    for n, (key, entry) in enumerate(rows.items(), 1):
        item = raw[key]
        source, path, a, b, focus, crop = evidence(key, entry, item)
        if not isinstance(entry.get("cases"), list) or not all(
            isinstance(i, str) for i in entry["cases"]
        ):
            raise ValueError(f"Declare case IDs for {key}. Use [] for a new discovery.")
        for case in entry["cases"]:
            check_case(case, source)
        kind = sources.setdefault(source, "s" + str(len(sources) + 1))
        report["sources"][kind] = source
        shots = []
        for value in item.get("screenshots", []):
            shot = resolve_asset(value, root, IMAGE_FORMATS)
            if shot is None:
                raise ValueError(f"Missing or unsafe screenshot for {key}")
            shots.append(url(shot, out))
        row = {
            "key": key,
            "num": n,
            "area": text(entry.get("area", ""), key + " area", True),
            "operator": text(entry.get("operator", ""), key + " operator", True),
            "kind": kind,
            "start": a,
            "end": b,
            "focus": focus,
            "length": videos[path][0],
            "full": url(path, out),
            "cropped": bool(crop),
            "shots": shots,
        }
        for field, base in (
            ("task", "step"),
            ("headline", "user_words"),
            ("impact", "impact_on_task"),
            ("detail", "observed_state"),
        ):
            row[field] = text(entry.get(field, item.get(base)), key + " " + field)
        # As said, before anyone shortened it for the table.
        row["words"] = text(item.get("user_words", row["headline"]), key + " user_words")
        intervals.append((row, path, a, b, crop))
        report["rows"].append(row)
    # A completed observation with no friction has its own reviewed footage. It never creates a customer row.
    for key, entry in unique(view.get("clean_checks", []), "clean check").items():
        if key in covered:
            raise ValueError(f"Conflicting outcomes for {key}")
        source, path, a, b, focus, crop = evidence(key, entry, entry)
        check_case(key, source)
        text(entry.get("observation"), key + " observation")
        intervals.append((None, path, a, b, crop))
    missing = required.keys() - covered
    if missing:
        raise ValueError("Unexercised scenarios: " + ", ".join(sorted(missing)))
    return report, intervals, len(videos), len(required)


def safe_json(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def write_report(report, clips, out):
    words = labels(report["lang"])
    page = TEMPLATE.read_text(encoding="utf-8")
    if report.get("regression"):
        words.update(finding=words["observation"], effect_on_task=words["outcome"],
                     table=words["regression_table"], search_hint=words["search_evidence"])
    if report.get("inlineOnly"):
        words["clip_failed"] = words["inline_error"]
        # The portable edition keeps the same light table even on a dark desktop.
        page = page.replace("<html ", '<html data-theme="light" ', 1)
    if "review" in report:
        for name in ("css", "js"):
            extra = (TEMPLATE.parent / f"review.{name}").read_text(encoding="utf-8")
            marker = "/*REVIEW_" + name.upper() + "*/"
            if page.count(marker) != 1:
                raise ValueError("Invalid review marker")
            page = page.replace(marker, extra)

    page = re.sub(r"\{\{(\w+)\}\}", lambda m: html.escape(words[m[1]]), page)
    for token in ("<!--VIDEO_DATA-->", "<!--REPORT_DATA-->", "<!--REPORT_TITLE-->"):
        if page.count(token) != 1:
            raise ValueError(f"Invalid template marker {token}")
    page = page.replace("<!--VIDEO_DATA-->", safe_json(clips))
    page = page.replace("<!--REPORT_DATA-->", safe_json({**report, "labels": words}))
    page = page.replace("<!--REPORT_TITLE-->", html.escape(report["title"]), 1)
    save(page, out)


def save(page, out):
    """Replace the file in one step, or leave the last complete one alone."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=out.parent, prefix=".report-", delete=False
    ) as handle:
        tmp_path = Path(handle.name)
        try:
            handle.write(page)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp_path, out)
    finally:
        tmp_path.unlink(missing_ok=True)


def pack(intervals, crop_top):
    """Encode each interval once. Never export a clean check in the operator table."""
    clips, dedup = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for row, path, a, b, crop in intervals:
            ident = path, a, b, tuple(crop or [])
            if ident not in dedup:
                data = encode(path, a, b, Path(tmp) / "clip.mp4", crop_top, crop)
                if row is None:
                    continue
                code = str(len(clips) + 1)
                clips[code] = data
                dedup[ident] = code
            if row is not None:
                row["clip"] = dedup[ident]
    return clips


def build(args):
    report, intervals, video_count, case_count = prepare(args)
    out = args.output.resolve()
    clips = pack(intervals, args.crop_top)
    write_report(report, clips, out)
    print(
        f"{out} · {case_count} cases · {len(report['rows'])} rows · {len(clips)} embedded clips · {video_count} recordings"
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("scope", "candidate", "view", "output"):
        ap.add_argument("--" + name, type=Path, required=True)
    for name in ("brief", "evidence-root"):
        ap.add_argument("--" + name, type=Path)
    ap.add_argument("--title")
    ap.add_argument("--lang", choices=LANGUAGES, help="Labels. Default: the language of the findings")
    ap.add_argument(
        "--crop-top", type=int, default=0, help="Exclude N header pixels from all clips"
    )
    args = ap.parse_args()
    if args.crop_top < 0 or args.crop_top % 2:
        ap.error("--crop-top must be a nonnegative even number")
    if args.output.suffix.lower() != ".html" or args.output.is_symlink():
        ap.error("Supply an HTML output file, not a symbolic link")
    try:
        build(args)
    except (
        KeyError,
        TypeError,
        IndexError,
        OSError,
        ValueError,
        subprocess.CalledProcessError,
    ) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
