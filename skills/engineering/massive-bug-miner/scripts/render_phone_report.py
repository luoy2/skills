#!/usr/bin/env python3
"""Build a report without video for a phone: pictures, words, draft tickets and one approval.

It reads the operator report and the investigation. The pictures are frames of the reviewed clips,
so a crop made for privacy holds here too. The recording stays where it is; the report names its file
and second. Beside the page it writes OUTPUT.offer.json: exactly what the approval at the end covers.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote

from labels import labels
from render_operator_report import probe, read, save, text
from render_review import assemble, digest, read_filing, read_operator

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "phone-report.html"
LIMIT = 8_000_000
# Longest side of a wide and of a tall picture, and the JPEG scale (2 is best). Coarser until the page fits.
STEPS = ((1400, 1100, 3), (1200, 960, 5), (1000, 840, 7), (800, 720, 10), (640, 600, 14), (480, 480, 24))


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def clock(second):
    tenths = round(second * 10)
    seconds = f"{tenths / 10:.1f} s"
    return seconds if tenths < 600 else f"{tenths // 600}:{tenths // 10 % 60:02d}.{tenths % 10} ({seconds})"


def moments(row):
    """One to three pictures: the seconds of the recording the investigator named, else the key frame."""
    wanted = row.get("review", {}).get("stills") or [row["focus"]]
    if not isinstance(wanted, list) or len(wanted) > 3:
        raise ValueError(f"Name one to three stills for {row['key']}")
    result = []
    for entry in wanted:
        at, crop = (entry.get("at"), entry.get("crop")) if isinstance(entry, dict) else (entry, None)
        if type(at) not in (int, float) or not math.isfinite(at) or not row["start"] <= at <= row["end"]:
            raise ValueError(f"A still of {row['key']} lies outside its clip")
        if crop is not None and (not isinstance(crop, list) or len(crop) != 4
                                 or any(type(n) is not int or n < 0 for n in crop) or not all(crop[2:])):
            raise ValueError(f"Give the crop of {row['key']} as x, y, width, height")
        result.append((at, crop))
    return result


def take(report, clips, folder):
    """Every frame once, in full size. Returns them by row, each with its size."""
    frames = {}
    for row in report["rows"]:
        clip = folder / f"clip-{row['clip']}.mp4"
        if not clip.exists():
            clip.write_bytes(base64.b64decode(clips[row["clip"]]))
        length, width, height = probe(clip)
        frames[row["key"]] = []
        for at, crop in moments(row):
            cut = []
            if crop:
                x, y, w, h = crop
                if x + w > width or y + h > height:
                    raise ValueError(f"The crop of {row['key']} is larger than its clip, {width}×{height}")
                cut, width_, height_ = ["-vf", f"crop={w}:{h}:{x}:{y}:exact=1"], w, h
            else:
                width_, height_ = width, height
            shot = folder / f"{row['num']}-{len(frames[row['key']])}.png"
            second = max(0, min(at - row["start"], length - 0.05))
            ffmpeg("-ss", round(second, 3), "-i", clip, "-frames:v", 1, *cut, shot)
            if not shot.exists():
                raise ValueError(f"No picture at second {at} for {row['key']}")
            frames[row["key"]].append((shot, at, width_, height_))
    return frames


def shrink(shot, width, height, step):
    wide, tall, scale = step
    side = min(1, (wide if width >= height else tall) / max(width, height))
    small = shot.with_suffix(".jpg")
    ffmpeg("-i", shot, "-vf", f"scale={max(2, round(width * side))}:{max(2, round(height * side))}:flags=lanczos",
           "-q:v", scale, small)
    return base64.b64encode(small.read_bytes()).decode("ascii")


def pack(frames, room):
    """The finest step at which all pictures together fit."""
    for step in STEPS:
        packed, size = {}, 0
        for shot, _, width, height in (f for row in frames.values() for f in row):
            packed[shot] = shrink(shot, width, height, step)
            size += len(packed[shot])
            if size >= room:
                break
        else:
            return packed
    raise ValueError("The page stays above 8 MB. Name fewer stills, or split the round")


def paint(report, frames, packed):
    w = labels(report["lang"])
    review = report.get("review")
    tickets = {t["id"]: t for t in review["tickets"]} if review else {}
    esc = html.escape
    parts = []

    def add(tag, content, cls=""):
        parts.append(f"<{tag}{f' class={chr(34)}{cls}{chr(34)}' if cls else ''}>{content}</{tag}>")

    def said(key, value):
        return f"<b>{esc(w[key])}{esc(w['between'])}</b>{esc(value)}"

    def fold(title, body):
        return f"<details><summary>{esc(title)}</summary>{body}</details>"

    add("h1", esc(report["title"]))
    add("p", esc(" · ".join(filter(None, (report[k] for k in ("round", "period", "badge"))))), "meta")
    if report["subtitle"]:
        add("p", esc(report["subtitle"]))
    if not report["rows"]:
        add("p", esc(w["no_friction"]))
    files, shown = {}, {}
    for row in report["rows"]:
        name = unquote(row["full"])
        files[name] = None
        add("h2", f"{row['num']}. {esc(row['headline'])}")
        add("p", esc(" · ".join(filter(None, (report["sources"][row["kind"]], row["operator"], row["task"])))), "meta")
        pictures = []
        for shot, at, width, height in frames[row["key"]]:
            alt = w["still_of"].format(file=name, at=clock(at))
            shape = "wide" if width >= height else "tall"
            pictures.append(f'<img class="{shape}" alt="{esc(alt)}" width="{width}" height="{height}" '
                            f'src="data:image/jpeg;base64,{packed[shot]}">')
        times = ", ".join(clock(at) for _, at, _, _ in frames[row["key"]])
        add("figure", f'<div class="stills">{"".join(pictures)}</div>'
                      f'<figcaption>{esc(name)} · {times}</figcaption>')
        # Reports made before the table kept the words as said have only the headline.
        if row.get("words", row["headline"]) != row["headline"]:
            add("blockquote", esc(text(row["words"], "words")))
        add("p", said("effect", row["impact"]))
        if not review:
            add("p", said("seen", row["detail"]))
            continue
        note = row["review"]
        add("p", said("cause", note["analysis"]))
        checked = [f"<p>{said(k, v)}</p>" for k, v in [("seen", row["detail"])] + [
            (k, note[k]) for k in ("reproduction", "evidence", "limits")]]
        # What goes into a ticket is approved with it, so it must not be folded away.
        parts += checked if "proposal" in note else [fold(w["how_checked"], "".join(checked))]
        if "existing" in note:
            add("p", said("existing", note["existing"]))
        elif "no_issue" in note:
            add("p", said("no_ticket", note["no_issue"]))
        elif note["proposal"] in shown:
            add("p", esc(w["part_of"].format(id=note["proposal"], n=shown[note["proposal"]])))
        else:
            ticket = tickets[note["proposal"]]
            shown[ticket["id"]] = row["num"]
            receipt = ticket.get("receipt")
            state = (f'<span class="tag ok">{esc(w["opened"])} {esc(receipt["key"])}</span>' if receipt else
                     f'<span class="tag">{esc(w["not_opened"])}</span>' if report["filed"] else "")
            add("h3", f'{esc(w["draft_ticket"].format(id=ticket["id"]))} · {esc(ticket["title"])} {state}'.rstrip())
            if receipt:
                add("p", esc(receipt["url"]))
            add("p", f"<b>{esc(w['steps'])}</b>")
            add("ol", "".join(f"<li>{esc(s)}</li>" for s in ticket["steps"]), "steps")
            add("p", said("expected", ticket["expected"]))
            add("p", said("scope", ticket["scope"]))
            add("p", f"<b>{esc(w['criteria'])}</b>")
            add("ul", "".join(f"<li>{esc(c)}</li>" for c in ticket["criteria"]), "list")
            parts.append(fold(w["whole_ticket"], f'<pre>{esc(ticket["body"])}</pre>'))
    add("h2", esc(w["about_trial"]))
    about = list(report["details"])
    if review:
        about += [[w["run"], review["run"]], [w["version"], review["version"]]]
    if files:
        about.append([w["recordings"], w["kept_local"].format(files=", ".join(files))])
    for name, value in about:
        add("p", f"<b>{esc(name)}{esc(w['between'])}</b>{esc(value)}")
    if tickets and not report["filed"]:
        if review["tracker"]:
            lines = "".join(f'<li><b>{esc(t["id"])}</b> · {esc(t["title"])}</li>' for t in tickets.values())
            add("div", f'<h2>{esc(act(report))}</h2><ul class="offer">{lines}</ul><p>{esc(w["approve_covers"])}</p>', "ask")
        else:
            add("p", esc(w["no_tracker"]))
    page = TEMPLATE.read_text(encoding="utf-8")
    for token, value in (("<!--LANG-->", w["html_lang"]), ("<!--TITLE-->", esc(report["title"])),
                         ("<!--PAGE-->", "\n".join(parts))):
        if page.count(token) != 1:
            raise ValueError(f"Invalid template marker {token}")
        page = page.replace(token, value)
    return page


def act(report):
    """The words of the approval, on the page and on the button of an inbox."""
    review = report["review"]
    ids = [t["id"] for t in review["tickets"]]
    return labels(report["lang"])["approve" if len(ids) > 1 else "approve_one"].format(
        ids=", ".join(ids), tracker=review["tracker"].split("://", 1)[1])


def build(args):
    original, output = args.operator.resolve(), args.output.resolve()
    if output == original or args.output.is_symlink() or output.suffix.lower() != ".html":
        raise ValueError("Use a separate HTML file for the phone report")
    report, clips, sha = read_operator(original)
    title = report["title"]
    receipts, offered = read_filing(args)
    if args.review:
        source = read(args.review)
        assemble(report, source, sha, receipts, offered)
        drafts = {p["id"]: p for p in source["proposals"]}
        for ticket in report["review"]["tickets"]:
            ticket.update({k: drafts[ticket["id"]][k] for k in ("steps", "expected", "scope", "criteria")})
        observed = {f["id"]: f for f in source["findings"]}
        for row in report["rows"]:
            row["review"]["stills"] = observed[row["key"]].get("stills")
    elif receipts:
        raise ValueError("Receipts need the investigation they belong to")
    report.update(title=args.title or title, filed=receipts is not None)
    with tempfile.TemporaryDirectory() as folder:
        frames = take(report, clips, Path(folder))
        words = len(paint(report, frames, dict.fromkeys(
            (shot for row in frames.values() for shot, *_ in row), "")).encode("utf-8"))
        page = paint(report, frames, pack(frames, LIMIT - words))
    save(page, output)
    review = report.get("review")
    tickets = review["tickets"] if review and review["tracker"] and not report["filed"] else []
    offer = {"report_sha256": digest(page.encode("utf-8")), "tracker": review["tracker"] if review else None,
             "approve": act(report) if tickets else None,
             "tickets": [{k: t[k] for k in ("id", "title", "body_sha256")} for t in tickets]}
    if not report["filed"]:
        save(json.dumps(offer, ensure_ascii=False, indent=2) + "\n", output.with_suffix(".offer.json"))
    print(f"{output} · {len(report['rows'])} findings · {sum(map(len, frames.values()))} stills · "
          f"{len(page.encode('utf-8')) / 1e6:.1f} MB")
    print("approve: " + (offer["approve"] or "nothing"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ("operator", "output", "review", "receipts", "offer"):
        parser.add_argument("--" + key, type=Path, required=key in {"operator", "output"})
    parser.add_argument("--title", help="The outcome in one sentence. Default: the title of the operator report")
    args = parser.parse_args()
    try:
        build(args)
    except (IndexError, KeyError, TypeError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
