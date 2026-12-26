#!/usr/bin/env python3
"""Film one operator's browser and note the second of every action.

  film.py start FOLDER URL [--size 1280x800 | --device "iPhone 15"] [--browser webkit]
  film.py do FOLDER click e12          any command of playwright-cli: snapshot, click, fill, press, mousewheel, ...
  film.py stop FOLDER                  closes the browser and leaves FOLDER/film.mp4

Playwright's own command line drives and films a fresh browser profile. This script adds what a finding needs:
"do" prints the seconds of the film, keeps them in FOLDER/timeline.jsonl and takes a picture after the action.
Needs playwright-cli (npm install -g @playwright/cli@latest), ffmpeg and ffprobe. PLAYWRIGHT_CLI names another path.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path


# An empty page first, so that the film holds the first look at the product. The tag gives a phone its real width.
BLANK = "data:text/html,<meta name=viewport content=width=device-width>"


def cli(folder, *command, check=True):
    session = "film-" + hashlib.sha256(str(folder).encode()).hexdigest()[:10]
    run = subprocess.run([os.environ.get("PLAYWRIGHT_CLI", "playwright-cli"), "-s=" + session, *command],
                         cwd=folder, capture_output=True, text=True)
    if check and run.returncode:
        raise RuntimeError((run.stderr or run.stdout).strip() or f"{command[0]} failed")
    return run


def state(folder):
    return json.loads((folder / "film.json").read_text(encoding="utf-8"))


def start(folder, args):
    if folder.exists() and any(folder.iterdir()):
        raise ValueError("Give every film its own new folder")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    options = [f"--{key}={value}" for key in ("device", "browser") if (value := getattr(args, key))]
    cli(folder, "open", BLANK, *options)
    try:
        if not args.device:
            cli(folder, "resize", *args.size.split("x"))
        seen = cli(folder, "--raw", "eval", "() => [innerWidth, innerHeight].join('x')").stdout
        width, height = (int(n) // 2 * 2 for n in re.search(r"(\d+)x(\d+)", seen).groups())
        cli(folder, "video-start", "raw.webm", f"--size={width}x{height}")
        (folder / "film.json").write_text(json.dumps({"started": time.time()}) + "\n", encoding="utf-8")
        cli(folder, "video-show-actions")
    except BaseException:
        cli(folder, "close", check=False)
        raise
    do(folder, ["goto", args.url])


def do(folder, command):
    if not command:
        raise ValueError("Name a playwright-cli command")
    began = state(folder)["started"]
    log = folder / "timeline.jsonl"
    number = len(log.read_text(encoding="utf-8").splitlines()) + 1 if log.exists() else 1
    first = time.time() - began
    run = cli(folder, *command, check=False)
    last = time.time() - began
    picture = f"{number:03d}.png"
    cli(folder, "screenshot", f"--filename={picture}", check=False)
    entry = {"from": round(first, 1), "to": round(last, 1), "do": command, "picture": picture}
    if run.returncode:
        entry["failed"] = True
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"film {first:.1f}–{last:.1f} s · {folder / picture}\n{run.stdout}{run.stderr}".rstrip())
    return run.returncode


def stop(folder):
    began = state(folder)["started"]
    cli(folder, "video-stop")
    wall = time.time() - began
    cli(folder, "close", check=False)
    film = folder / "film.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", folder / "raw.webm", "-an", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", film], check=True)
    length = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                            "-of", "default=nw=1:nk=1", film]))
    print(f"{film} · {length:.1f} s")
    if abs(length - wall) > 1.5:
        raise RuntimeError(f"The film is {length:.1f} s long, the clock says {wall:.1f} s. "
                           "Check the seconds in the timeline against the picture before you use them")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("start", "do", "stop"))
    parser.add_argument("folder", type=Path)
    # Everything after "do FOLDER" belongs to playwright-cli, options included.
    if sys.argv[1:2] == ["do"] and len(sys.argv) > 2:
        args, rest = parser.parse_args(sys.argv[1:3]), sys.argv[3:]
    else:
        parser.add_argument("url", nargs="?")
        parser.add_argument("--size", default="1280x800")
        parser.add_argument("--device")
        parser.add_argument("--browser")
        args, rest = parser.parse_args(), []
    folder = args.folder.resolve()
    try:
        if args.action == "start":
            if not args.url:
                parser.error("start needs a URL")
            if not re.fullmatch(r"\d+x\d+", args.size):
                parser.error("Write the size as 1280x800")
            start(folder, args)
        elif args.action == "do":
            raise SystemExit(do(folder, rest))
        else:
            stop(folder)
    except FileNotFoundError as exc:
        parser.error(f"Not found: {exc.filename}")
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
