# Usage guide

## Your folder

`CC Dreamina Assistant` in your home folder. Use another place with `python -m ccda --workspace "/path/to/folder"` or the `CCDA_HOME` variable.

| Inside | What it is |
|---|---|
| `profile.json` | Your look, models and choices |
| `songs/` | One folder per song: `song.json`, audio, timed lyrics |
| `refs/` | Your character pictures. Optional extras below |
| `planning/` | Plans to read, the full queue, the song order |
| `production.db` | Your progress. Back this up |
| `media/`, `renders/`, `videoforge/` | Results |

## Tips for better videos

- Give 2 or 3 clear pictures of the same character. Use the same outfit in each.
- Label lyrics with `[Intro]`, `[Verse]`, `[Pre-Chorus]`, `[Chorus]`, `[Breakdown]`, `[Bridge]` and `[Outro]`.
- Start with **top priority** shots. They are the smallest set that already makes a good short video.
- Reject freely. **None are good, do it again** puts the shot back in line.
- Name a file with the shot's ID to file it by hand, for example `PaperLantern-1a2b_3c4d5_anime_look.png`.

## Optional reference pictures

Put these in `refs/` and they are added to matching prompts:

- `STYLE anime.png`, `STYLE comic.png` and so on: one picture in the style you want.
- `ENV rooftop anime.png`: a location. `planning/SHARED_ASSET_QUEUE.md` lists the ones your songs use, with prompts.

## profile.json

The Settings page covers the common choices. Edit the file for the rest, then press **Refresh songs**.

| Key | Meaning |
|---|---|
| `characters` | Each has `name`, `noun` ("the woman"), `pronoun` (he, she, they), `drawn` and `real` descriptions, `drawn_only`, `always`, `avoid`, and `refs` as `{"drawn": [["refs/a.png", "face"]], "real": []}` |
| `lead`, `partner`, `double` | Which character is the lead, who joins love songs, and who appears in songs about facing yourself |
| `cast_rules` | `[{"match": "Album name", "cast": "guest"}]` brings a guest into matching songs |
| `main_style`, `styles`, `realistic` | Style choice, your own styles as `[name, prompt, avoid]`, realistic shots on or off |
| `models` | `clip` and `look`: `model`, `resolution`, `mode`, `require_free` |
| `pins` | `[["first 8 characters of the song ID", "why"]]`. These go first, in order |
| `genre_filter` | `"edm"` plans only electronic songs |
| `released` | `{"song id": "video link"}` takes finished songs out of the queue |

### Direct a song yourself

Add `data/treatments.json`, keyed by the first 8 characters of the song ID:

```json
{"1a2b3c4d": {"style": "anime", "why": "…", "concept": "…", "worlds": ["rooftop", "sky", "city"], "beats": [
  {"on": "harbor lights go out", "env": "rooftop", "act": "{A} runs along the edge as the lights die behind {A}", "expr": "fearless", "pose": "full sprint", "cam": "fast tracking shot"},
  {"on": "@bridge", "env": "void", "act": "{A} sits in one pool of light"}
]}}
```

`on` is part of a lyric line, or `@intro`, `@chorus:2`, `@bridge`, `@outro`. `{A}` is the lead and `{B}` the other person.

## Command line

`python -m ccda` plus:

| Command | Does |
|---|---|
| `start`, `serve` | Open the page, or run it without opening a browser |
| `scan` | Re-read songs and rebuild plans |
| `next 5`, `status`, `assets` | What to do next, progress, which references exist |
| `add FILE [SHOT ID]` | File a result by hand |
| `suno LINK` | Add songs through CC-Suno-Downloader |
| `slices SONG [vocals.wav]` | Cut vocal pieces for lip sync, best from a separated vocal |
| `build SONG draft` or `final` | Make the video |
| `videoforge SONG` | Save a VideoForge job |
| `bundle SONG` | One folder that renders on any computer with Python and FFmpeg |

`SONG` is the first 8 characters of its ID.

## Problems

- **Page does not open:** go to http://127.0.0.1:8771.
- **Download was not filed:** it only watches your Downloads folder. Set others with `{"downloads": ["…"]}` in `config.json` in your folder.
- **Computer is slow while streaming:** checks and renders drop to one low-priority worker while OBS is open.
- **Cuts feel off:** add an `.lrc` file, then press **Refresh songs**.
