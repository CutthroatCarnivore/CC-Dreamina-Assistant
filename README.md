<p><img src="assets/logo.svg" width="96" alt="CC Dreamina Assistant logo"></p>

# CC Dreamina Assistant

**By Cutthroat Carnivore.** Turn your song into a music video, one simple step at a time.

Give it a song. It plans every shot to the lyrics and the beat, and writes the prompts. You make each picture and clip in [Dreamina](https://dreamina.capcut.com). It names, checks and sorts what you download, then cuts the video for you.

![The main screen: one shot, four steps](docs/screenshots/3-do-this-now.png)

**You press Generate yourself, always.** This tool never opens, fills in or submits anything on Dreamina. Dreamina's rules prohibit automation on its unlimited plans.

## Install

1. Open the [latest release](https://github.com/CutthroatCarnivore/CC-Dreamina-Assistant/releases/latest) and download the **CC-Dreamina-Assistant** zip.
2. Unzip it.
3. Start it:

| Computer | Do this |
|---|---|
| Mac | Right-click **Start.command**, choose **Open**, then **Open** again. The second time, a double-click is enough. If macOS blocks it, go to System Settings, Privacy & Security, and press **Open Anyway**. |
| Windows | Double-click **Start.bat** |
| Linux | Run `./start.sh` |

It opens in your browser. It needs Python 3.9 or newer and FFmpeg. If one is missing, the launcher tells you how to get it. There is nothing else to install.

## Use

1. **Set up your look.** Your name, what you look like, a drawing or photo of your character, and the style you want.
2. **Add a song.** Pick the file and paste the lyrics. An `.lrc` file with timed lyrics gives exact cuts.
3. **Do the step on screen.** Drag the pictures into Dreamina, copy the words, check the settings, click Generate, then press **I clicked it**.
4. **Download the result** to your normal Downloads folder. It gets filed by itself.
5. **Pick the good one.** Approved pictures become the first frame of a clip.
6. **Make a draft** any time. **Make the finished video** when every shot is done. You get a 1920x1080 video, vertical cuts, and captions if you added timed lyrics.

![Choosing between two results](docs/screenshots/4-pick.png)

More detail: [Usage guide](docs/USAGE.md).

## What you can change

- **Video and picture model.** Type the name Dreamina shows. The defaults are Seedance 2.5 and Seedream 5.5.
- **Credit protection.** On by default. If Dreamina shows any price other than 0, the shot is marked blocked instead of done. Turn it off in Settings if you pay for shots.
- **Style.** Realistic, TV fight anime, city-pop, risograph, gritty comic or cartoon. Or let it pick for each song.
- **Everything else** is in one readable `profile.json`. See the [usage guide](docs/USAGE.md#profilejson).

## Works with

- **[CC-Suno-Downloader](https://github.com/CutthroatCarnivore/CC-Suno-Downloader):** paste a Suno song, album or playlist link and reuse the files you already exported.
- **VideoForge:** one button saves a job for lyric, visualizer and loop videos. VideoForge is not public yet, but the file format is documented.
- Your own tools, through the [documented files and commands](docs/INTEGRATIONS.md).

## Your files stay yours

Everything personal lives in one folder on your computer: **CC Dreamina Assistant** in your home folder. That covers songs, lyrics, pictures, prompts and progress. It is never inside the program, so updating or sharing the program cannot leak it. The page only answers on your own computer and sends nothing anywhere. Pasting a Suno link is the one exception, because CC-Suno-Downloader then reads that public page.

Only use music, faces and characters you have the right to use.

## Update

Download the new release and start it. Your work is still there.

## Limits

- The quality score finds technical problems: black frames, freezes, unwanted cuts, wrong size, wrong opening frame. It cannot judge a face or a performance. You do that.
- Plans are written by rules, not by a person. Read a plan before you spend an hour on it.
- Beat detection expects one steady tempo.
- Dreamina changes its models, prices and rules. Always trust the price on its page over this tool.
- Tested automatically on macOS, Windows and Linux with generated files.

## Tests

`python tests/test_all.py`

## License

[MIT](LICENSE). No third-party code is included. See [third-party notes](docs/THIRD_PARTY.md).

Independent project. Not affiliated with Dreamina, CapCut, ByteDance or Suno.
