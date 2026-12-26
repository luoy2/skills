# Filming the browser

An operator needs a film of the whole session and the second at which each thing happened. Use the first way that works where you are.

## 1. Playwright, from the shell

Playwright's command line keeps one browser open between commands and films it. `scripts/film.py` adds the seconds: it prints them for each action, writes `timeline.jsonl`, takes a picture after each action, and leaves an MP4.

```sh
npm install -g @playwright/cli@latest       # once; ask before installing
python3 "$S/scripts/film.py" start a https://preview.example.org --device "iPhone 15"
python3 "$S/scripts/film.py" do a snapshot                # what can be pressed, with a reference for each
python3 "$S/scripts/film.py" do a click e12
python3 "$S/scripts/film.py" do a fill e15 "Trip notes"
python3 "$S/scripts/film.py" do a mousewheel 0 600
python3 "$S/scripts/film.py" stop a                       # a/film.mp4
```

- One new folder for each operator. Each gets a fresh browser profile, so two can run side by side.
- `start` takes `--size 1280x800` for a desktop, or `--device`; `--browser webkit` is closest to Safari. If the browser is missing, the error names the install command.
- Judge by the picture, as a user would. A snapshot only serves to point at something.
- What is typed stands in the film and in `timeline.jsonl`. Never type a real password. If a sign-in is needed, start at `about:blank`, then `do a state-load state.json` with a test account prepared earlier, then `do a goto URL`. That state file is a credential.
- `stop` compares the length of the film with the clock and says so if the seconds cannot be trusted.

## 2. Playwright, from MCP

The Playwright MCP server films when it was started with `--caps=devtools`: `browser_start_video` with a file name and the size of the viewport, `browser_video_show_actions`, and `browser_stop_video` at the end. Note the time when the film starts and before each action; the difference is the second.

## 3. Playwright, in a script of your own

`browser.new_context(record_video_dir="a", record_video_size={"width": 1280, "height": 800})`, in JavaScript `recordVideo`. Name the size: without it the film is scaled down to fit 800×800. The film starts with the page and is written only when the context is closed.

## 4. Other recorders

| Where | How |
| --- | --- |
| Chrome through chrome-devtools-mcp | `screencast_start`, `screencast_stop` |
| Android device or emulator | `adb shell screenrecord /sdcard/a.mp4`, three minutes at most per file |
| iOS simulator | `xcrun simctl io booted recordVideo a.mp4`, end it with Ctrl-C |
| A desktop app | the system's own recorder, limited to the one window |

A recorder of the whole screen also films notifications and other windows. Use it only on a screen kept for the test.

## Before the real take

Film a few seconds, then check that they play, that the text is readable, and that the seconds agree:

```sh
ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 a/film.mp4
```

The reports read WebM, MP4, MOV, M4V and OGV. Start before the first real action, stop after the last result, and do not cut out the waiting.
