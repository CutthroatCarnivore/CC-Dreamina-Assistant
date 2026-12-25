# Integrations

Everything is plain files and one command line. Nothing here submits to Dreamina.

## CC-Suno-Downloader

The assistant runs its JSON command line. It copies no code and starts no downloads.

```
python agent_cli.py inspect LINK                              -> {title, kind, tracks: [{id, title, duration, target_bpm, style_prompt}]}
python agent_cli.py plan SONG_ID --duration S --title T       -> {assets: {wav, mp3, lrc, track_art}, missing}
```

- Any error comes back as `{"status": "blocked", "reason": "…"}` and is shown as is.
- It is found next to this folder, or set `suno_downloader` in Settings. `suno_data` is passed as `CC_SUNO_DATA`.
- Audio is used where it already is.

Any program that answers these two commands works as a song source.

## VideoForge

`python -m ccda videoforge SONG` writes a `.vfjob` file. Set `videoforge_jobs` in `profile.json` to a VideoForge `Jobs` folder to drop jobs straight in.

| Bytes | Content |
|---|---|
| 0 to 3 | `CCV7` |
| 4 to 7 | Length of the JSON, unsigned 32-bit, little-endian, at most 2,000,000 |
| next | UTF-8 JSON: `title`, `style` 0 to 5, `artist` 0 to 11, `guest` -1 to 11, `height` 720, 1080 or 2160, `lyrics` as LRC text |
| rest | The audio file, unchanged |

Styles: 0 realistic, 1 fight anime, 2 city-pop, 3 risograph, 4 gritty comic, 5 cartoon. Give a character a `videoforge` number in `profile.json` to choose its VideoForge artist.

VideoForge makes lyric, visualizer and loop videos from its own library. This tool makes the film from your generated clips.

## Queue file

`planning/DREAMINA_QUEUE.jsonl`, one JSON object per line:

| Field | Meaning |
|---|---|
| `id`, `output`, `needs` | Permanent shot ID, file name to save as, IDs that must be approved first |
| `song`, `title`, `rank`, `tier`, `number`, `at` | Song and place in it. Tier A first |
| `kind`, `style`, `seconds` | `look` is a picture, `clip` is a video |
| `prompt`, `negative` | Words to paste, words to avoid |
| `refs` | Pictures in upload order, with roles |
| `settings` | Model, mode, resolution, `require_free` |

## Local page

`http://127.0.0.1:8771`, this computer only. `GET /api/home?song=ID` returns the next step, results to review and all songs. Requests from other websites are refused. These routes may change between versions. The files above are the stable interface.
