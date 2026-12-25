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
    if "review" in report or not isinstance(clips, dict) or not isinstance(report["rows"], list):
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
    body = ["## 问题来源", "", origin["run"], "", "版本与环境　" + origin["version"],
            "", "试用表 SHA-256　`" + origin["operator_sha256"] + "`"]
    for r in members:
        obs = r["review"]
        source = " · ".join(filter(None, (report["sources"][r["kind"]], r.get("operator"))))
        body += ["", f"### 原表 {r['num']:02d} · {r['key']} · {r['task']}", "",
                 f"{source}　{r['start']:.2f}–{r['end']:.2f} 秒",
                 "", r["headline"], "", r["detail"], "", "影响　" + r["impact"],
                 "", "复现　" + obs["reproduction"], "", "调查　" + obs["analysis"],
                 "", "证据　" + obs["evidence"], "", "边界　" + obs["limits"]]
    provenance = "\n".join(body)
    body += ["", "## 复现步骤", ""]
    body += [f"{i}. {s}" for i, s in enumerate(lines(item, "steps"), 1)]
    body += ["", "## 预期结果", "", text(item["expected"], "expected"),
             "", "## 范围", "", text(item["scope"], "scope"), "", "## 验收条件", ""]
    body += [f"- [ ] C{i} {s}" for i, s in enumerate(lines(item, "criteria"), 1)]
    markdown = "\n".join(body)
    return {"id": key, "title": title, "body": markdown, "body_sha256": fingerprint(markdown),
            "source_lines": provenance.count("\n") + 1,
            "rows": [r["num"] for r in members]}


def verify_receipts(receipts, tickets):
    check_keys(receipts, "approved receipts")
    approved = lines(receipts, "approved")
    confirmations = unique(receipts["receipts"], "receipt")
    if (len(set(approved)) != len(approved) or set(approved) != confirmations.keys()
            or not set(approved) <= tickets.keys()):
        raise ValueError("Read back exactly the approved proposals")
    urls = set()
    for key, result in confirmations.items():
        check_keys(result, "id key url title body verified")
        ticket = tickets[key]
        if (result["verified"] is not True or result["title"] != ticket["title"]
                or fingerprint(text(result["body"], "body")) != ticket["body_sha256"]):
            raise ValueError(f"Tracker read-back mismatch for {key}")
        link = tracker_link(result["url"])
        if link in urls:
            raise ValueError("Duplicate receipt. Consolidate before filing")
        urls.add(link)
        ticket["receipt"] = {"key": text(result["key"], "issue key"), "url": link}


def assemble(report, review, sha, receipts=None):
    check_keys(review, "operator_sha256 run version findings proposals")
    if review["operator_sha256"] != sha:
        raise ValueError("The review identifies a different operator report")
    origin = {"operator_sha256": sha, "run": text(review["run"], "run"),
              "version": text(review["version"], "version")}
    observations = unique(review["findings"], "investigation")
    proposals = unique(review["proposals"], "proposal")
    if observations.keys() != {r["key"] for r in report["rows"]}:
        raise ValueError("Investigate every operator row exactly once")
    groups = {key: [] for key in proposals}
    for r in report["rows"]:
        obs = observations[r["key"]]
        check_keys(obs, "id reproduction analysis evidence limits proposal existing no_issue")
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
        verify_receipts(receipts, tickets)
    suffix = "调查与拟票" if tickets else "调查结果"
    report["title"] += " · " + ("工单回填" if receipts is not None else suffix)
    report["review"] = {**origin, "tickets": list(tickets.values())}
    return tickets


def export(directory, tickets):
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    manifest = []
    for key, ticket in tickets.items():
        (directory / f"{key}.md").write_text(ticket["body"] + "\n", encoding="utf-8")
        manifest.append({k: ticket[k] for k in ("id", "title", "body_sha256", "rows")})
    (directory / "index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")


def build(args):
    original = args.operator.resolve()
    output = args.output.resolve()
    if (output.parent != original.parent or output == original or args.output.is_symlink()
            or output.suffix.lower() != ".html"):
        raise ValueError("Use a separate HTML file beside the original operator report")
    report, clips, sha = read_operator(original)
    receipts = read(args.receipts) if args.receipts else None
    if args.receipts and not isinstance(receipts, dict):
        raise ValueError("Expected verified receipts")
    tickets = assemble(report, read(args.review), sha, receipts)
    if args.drafts:
        export(args.drafts, tickets)
    write_report(report, clips, output)
    print(f"{output} · {len(report['rows'])} rows · {len(tickets)} proposals · "
          f"{sum('receipt' in t for t in tickets.values())} verified receipts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("operator", "review", "output", "receipts", "drafts"):
        parser.add_argument("--" + key, type=Path, required=key in {"operator", "review", "output"})
    args = parser.parse_args()
    try:
        build(args)
    except (IndexError, KeyError, TypeError, OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
