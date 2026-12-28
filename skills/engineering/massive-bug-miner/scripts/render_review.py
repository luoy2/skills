#!/usr/bin/env python3
"""Build an offline investigation or verified filing report. Never writes to a tracker."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

from labels import labels, language
from render_operator_report import read, text, unique, write_report


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(body):
    return digest(body.replace("\r\n", "\n").strip().encode("utf-8"))


def tracker_link(value):
    link = text(value, "tracker URL")
    parsed = urlsplit(link)
    if (parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username is not None
            or not parsed.path.strip("/") or parsed.query or "\\" in link
            or any(ord(c) <= 32 for c in link)):
        raise ValueError("Use a direct HTTP(S) issue link without credentials or query parameters")
    return link


def local_link(value):
    # Relative links can point to the sibling directory containing the full recordings.
    path = unquote(text(value, "local media"))
    if path.startswith(("/", "\\")) or ":" in path or "\\" in path or "\0" in path:
        raise ValueError("Expected a relative media link")
    return value


def read_operator(path):
    """Import data only. Rebuild the page from the installed template, never from input scripts."""
    data = path.read_bytes()
    raw = data.decode("utf-8")

    def block(name):
        marker = f'<script id="{name}" type="application/json">'
        if raw.count(marker) != 1 or "</script>" not in raw.split(marker, 1)[1]:
            raise ValueError(f"Missing or duplicate {name} data")
        return json.loads(raw.split(marker, 1)[1].split("</script>", 1)[0])

    report, clips = block("reportData"), block("videoData")
    if "review" in report or "regression" in report or not isinstance(clips, dict) or not isinstance(report["rows"], list):
        raise ValueError("Start with the original operator report")
    seen, used = set(), set()
    for n, row in enumerate(report["rows"], 1):
        key = text(row["key"], "origin")
        if key in seen or row["num"] != n or row["kind"] not in report["sources"]:
            raise ValueError("Inconsistent operator row mapping")
        seen.add(key)
        for field in ("task", "headline", "detail", "impact"):
            text(row[field], field)
        times = [row[f] for f in ("start", "focus", "end", "length")]
        if (not all(type(t) in (int, float) and math.isfinite(t) for t in times)
                or not 0 <= times[0] <= times[1] < times[2] <= times[3]):
            raise ValueError("Invalid original video interval")
        local_link(row["full"])
        for shot in row["shots"]:
            local_link(shot)
        clip = row["clip"]
        if clip not in used:
            movie = base64.b64decode(clips[clip], validate=True)
            if movie[4:8] != b"ftyp" or b"moov" not in movie or b"mdat" not in movie:
                raise ValueError("Invalid embedded MP4")
            used.add(clip)
    if used != clips.keys():
        raise ValueError("Unreferenced media in operator report")
    # Reports made before the labels had a language carry none. The labels come from the installed table.
    report["lang"] = language(report.get("lang"), report)
    report.pop("labels", None)
    return report, clips, digest(data)


def check_keys(obj, allowed):
    if set(obj) - set(allowed.split()):
        raise ValueError(f"Unexpected field in {obj.get('id', 'review')}")


def lines(item, field):
    values = item[field]
    if not isinstance(values, list) or not values:
        raise ValueError(f"Provide at least one {field} entry")
    return [text(value, field) for value in values]


def draft(item, members, report, origin):
    check_keys(item, "id title steps expected scope criteria")
    key = item["id"]
    title = text(item["title"], "title")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", key) or "\n" in title:
        raise ValueError("Use a simple proposal ID and a one-line title")
    w = labels(report["lang"])
    gap = w["between"]
    body = ["## " + w["ticket_source"], "", origin["run"], "", w["version"] + gap + origin["version"],
            "", w["table_sha"] + gap + "`" + origin["operator_sha256"] + "`"]
    for r in members:
        obs = r["review"]
        source = " · ".join(filter(None, (report["sources"][r["kind"]], r.get("operator"))))
        seconds = w["seconds"].format(start=f"{r['start']:.2f}", end=f"{r['end']:.2f}")
        body += ["", f"### {w['table_row'].format(n=format(r['num'], '02d'))} · {r['key']} · {r['task']}", "",
                 source + w["apart"] + seconds,
                 "", r["headline"], "", r["detail"], "", w["effect"] + gap + r["impact"],
                 "", w["reproduction"] + gap + obs["reproduction"], "", w["found"] + gap + obs["analysis"],
                 "", w["evidence"] + gap + obs["evidence"], "", w["limits"] + gap + obs["limits"]]
    provenance = "\n".join(body)
    body += ["", "## " + w["steps"], ""]
    body += [f"{i}. {s}" for i, s in enumerate(lines(item, "steps"), 1)]
    body += ["", "## " + w["expected"], "", text(item["expected"], "expected"),
             "", "## " + w["scope"], "", text(item["scope"], "scope"), "", "## " + w["criteria"], ""]
    body += [f"- [ ] C{i} {s}" for i, s in enumerate(lines(item, "criteria"), 1)]
    markdown = "\n".join(body)
    return {"id": key, "title": title, "body": markdown, "body_sha256": fingerprint(markdown),
            "source_lines": provenance.count("\n") + 1,
            "rows": [r["num"] for r in members]}


def tracker_home(value):
    """Where the tickets go: a repository or a project, not one of its issues."""
    link = tracker_link(value).rstrip("/")
    parts = urlsplit(link)
    if parts.fragment or parts.hostname == "github.com" and len(parts.path.strip("/").split("/")) != 2:
        raise ValueError("Name the tracker by the address of its repository or project")
    return link


def in_tracker(link, home):
    a, b = urlsplit(link), urlsplit(home)
    return a.hostname == b.hostname and (
        b.hostname != "github.com" or a.path.lower().startswith(b.path.lower() + "/"))


def check_offer(offer, approved, tickets, tracker):
    """What was opened is what the person saw: the same tracker, the same title, the same text."""
    offered = unique(offer["tickets"], "offered ticket")
    if offer["tracker"] != tracker:
        raise ValueError("The approval was for another tracker")
    for key in approved:
        if key not in offered or any(offered[key][f] != tickets[key][f] for f in ("title", "body_sha256")):
            raise ValueError(f"Ticket {key} is not the one that was offered for approval. Send a new report")


def verify_receipts(receipts, tickets, tracker=None, offer=None):
    check_keys(receipts, "approved receipts")
    approved = lines(receipts, "approved")
    confirmations = unique(receipts["receipts"], "receipt")
    if (len(set(approved)) != len(approved) or set(approved) != confirmations.keys()
            or not set(approved) <= tickets.keys()):
        raise ValueError("Read back exactly the approved proposals")
    if offer is not None:
        check_offer(offer, approved, tickets, tracker)
    urls = set()
    for key, result in confirmations.items():
        check_keys(result, "id key url title body verified")
        ticket = tickets[key]
        if (result["verified"] is not True or result["title"] != ticket["title"]
                or fingerprint(text(result["body"], "body")) != ticket["body_sha256"]):
            raise ValueError(f"Tracker read-back mismatch for {key}")
        link = tracker_link(result["url"])
        if tracker and not in_tracker(link, tracker):
            raise ValueError(f"{key} was opened outside the approved tracker")
        if link in urls:
            raise ValueError("Duplicate receipt. Consolidate before filing")
        urls.add(link)
        ticket["receipt"] = {"key": text(result["key"], "issue key"), "url": link}


def assemble(report, review, sha, receipts=None, offer=None):
    check_keys(review, "operator_sha256 run version tracker findings proposals")
    if review["operator_sha256"] != sha:
        raise ValueError("The review identifies a different operator report")
    origin = {"operator_sha256": sha, "run": text(review["run"], "run"),
              "version": text(review["version"], "version")}
    tracker = tracker_home(review["tracker"]) if "tracker" in review else None
    observations = unique(review["findings"], "investigation")
    proposals = unique(review["proposals"], "proposal")
    if observations.keys() != {r["key"] for r in report["rows"]}:
        raise ValueError("Investigate every operator row exactly once")
    groups = {key: [] for key in proposals}
    for r in report["rows"]:
        obs = observations[r["key"]]
        check_keys(obs, "id reproduction analysis evidence limits stills proposal existing no_issue")
        note = {k: text(obs[k], k) for k in ("reproduction", "analysis", "evidence", "limits")}
        if sum(k in obs for k in ("proposal", "existing", "no_issue")) != 1:
            raise ValueError("Choose exactly one disposition per finding")
        if "proposal" in obs:
            key = text(obs["proposal"], "proposal")
            if key not in groups:
                raise ValueError(f"Unknown proposal {key}")
            note["proposal"] = key
            groups[key].append(r)
        elif "existing" in obs:
            note["existing"] = tracker_link(obs["existing"])
        else:
            note["no_issue"] = text(obs["no_issue"], "no_issue")
        r["review"] = note
    if not all(groups.values()) or len({k.lower() for k in groups}) != len(groups):
        raise ValueError("Orphan or case-colliding proposal")
    tickets = {k: draft(p, groups[k], report, origin) for k, p in proposals.items()}
    if receipts is not None:
        verify_receipts(receipts, tickets, tracker, offer)
    kind = "title_filed" if receipts is not None else "title_drafts" if tickets else "title_review"
    report["title"] += " · " + labels(report["lang"])[kind]
    report["review"] = {**origin, "tracker": tracker, "tickets": list(tickets.values())}
    return tickets


def export(directory, tickets):
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    manifest = []
    for key, ticket in tickets.items():
        (directory / f"{key}.md").write_text(ticket["body"] + "\n", encoding="utf-8")
        manifest.append({k: ticket[k] for k in ("id", "title", "body_sha256", "rows")})
    (directory / "index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")


def read_filing(args):
    """The receipts, and what had been offered for approval before them."""
    receipts = read(args.receipts) if args.receipts else None
    offer = read(args.offer) if getattr(args, "offer", None) else None
    if args.receipts and not isinstance(receipts, dict) or offer is not None and (
            receipts is None or not isinstance(offer, dict)):
        raise ValueError("Expected verified receipts, and an offer only together with them")
    return receipts, offer


def build(args):
    original = args.operator.resolve()
    output = args.output.resolve()
    if (output.parent != original.parent or output == original or args.output.is_symlink()
            or output.suffix.lower() != ".html"):
        raise ValueError("Use a separate HTML file beside the original operator report")
    report, clips, sha = read_operator(original)
    tickets = assemble(report, read(args.review), sha, *read_filing(args))
    if args.drafts:
        export(args.drafts, tickets)
    write_report(report, clips, output)
    print(f"{output} · {len(report['rows'])} rows · {len(tickets)} proposals · "
          f"{sum('receipt' in t for t in tickets.values())} verified receipts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("operator", "review", "output", "receipts", "offer", "drafts"):
        parser.add_argument("--" + key, type=Path, required=key in {"operator", "review", "output"})
    args = parser.parse_args()
    try:
        build(args)
    except (IndexError, KeyError, TypeError, OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
