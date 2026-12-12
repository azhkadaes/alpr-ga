# Setting up the demo video on your own machine

These steps are what you need to watch, edit and render `project/`. It holds two cuts: the standalone cut (99.5 s, with sound) and the deck cut (45 s, muted). `project/index.html` holds one of them at a time; step 4 shows how to switch. Optional steps are only needed to remake the voice, the music or the footage.

## 1. Required: preview and render

1. **Install Node 22.19 or newer.** HyperFrames will not start on an older Node. With fnm:

   ```powershell
   winget install Schniz.fnm
   ```

   ```powershell
   fnm install 22
   ```

2. **Install ffmpeg** and make sure it is on `PATH`. HyperFrames uses it to render, and the scripts here use it to cut audio.

   ```powershell
   winget install Gyan.FFmpeg
   ```

3. **Have Google Chrome or Edge installed.** Studio runs in it, and the renderer uses its own copy of Chrome, which it downloads the first time.

4. **Pick the cut, then open Studio.** Run these from `video-demo/project`. The first line writes the standalone cut into `index.html`; use `node build-v3.mjs deck` for the deck cut:

   ```powershell
   node build-v3.mjs
   ```

   Then start Studio:

   ```powershell
   fnm exec --using=22 npx --yes hyperframes@0.10.23 preview
   ```

   It prints a `http://localhost:30xx` address. Open that address **in Chrome or Edge**, not in the Claude app's browser pane. The pane blocks the project's video and audio files (`ERR_BLOCKED_BY_CLIENT`), so the frame stays white and the timeline stays empty.

   If Chrome also shows a white frame, an ad or privacy blocker is the likely cause. Allow `localhost` in it, or try a private window with extensions off.

   If the frame still looks wrong, run the checks in step 5 for an error to fix.

5. **Check before rendering.** Run these from `video-demo/project`:

   ```powershell
   fnm exec --using=22 npx --yes hyperframes@0.10.23 check
   ```

   ```powershell
   fnm exec --using=22 npx --yes hyperframes@0.10.23 snapshot --at 16.6,27.4,44.8,52.7,86.5
   ```

   `check` should report no errors. The warnings that are kept on purpose are listed in `project/REVIEW.md`. `snapshot` writes PNG frames to `project/.hyperframes/artifacts/snapshots/`.

6. **Render.** Each command takes a few minutes:

   - Quick draft to review:

     ```powershell
     fnm exec --using=22 npx --yes hyperframes@0.10.23 render --quality draft
     ```

   - Final 1080p, 30 fps MP4:

     ```powershell
     fnm exec --using=22 npx --yes hyperframes@0.10.23 render
     ```

   Output goes to `project/renders/`. Render each cut after switching to it with `node build-v3.mjs` or `node build-v3.mjs deck`. Name the output with `-o`, for example `-o renders/alpr-demo-v3-deck.mp4`.

   If your C: drive is nearly full, set `TEMP` and `TMP` to a folder on another drive first. The renderer writes its frames there.

## 2. Credits to publish with the video

The music bed and effects track are pre-mixed by `voice/mix-v3.mjs` (see section 4). The soft alert on *Perlu verifikasi manual* is synthesised there. Two sound effects are CC BY and must be credited wherever the video is shown. They are listed in `project/assets/sfx/CREDITS.md`. The other effects are CC0. The music was generated locally with MusicGen (`facebook/musicgen-small`). Its model weights are CC-BY-NC 4.0, so check that licence before any commercial use.

## 3. Optional: remake the narration (your cloned voice)

1. Install Miniconda, then create the environment in `video-demo/voice/env`:

   ```powershell
   conda create -p .\env python=3.10 -y
   ```

2. Install CPU torch and the other packages:

   ```powershell
   .\env\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
   ```

   ```powershell
   .\env\python.exe -m pip install librosa soundfile inflect unidecode eng_to_ipa pypinyin jieba cn2an kokoro-onnx "transformers<5"
   ```

3. Get OpenVoice and install it from its folder:

   ```powershell
   git clone https://github.com/myshell-ai/OpenVoice openvoice-src
   ```

   ```powershell
   .\env\python.exe -m pip install -e .\openvoice-src --no-deps
   ```

4. Download the OpenVoice V2 converter from Hugging Face (`myshell-ai/OpenVoiceV2`, folder `converter/`). Put its `config.json` and `checkpoint.pth` in `voice/ckpt/converter/`.

5. Make the base lines with Kokoro: `hyperframes tts`, voice `af_heart`, the `say` text from `voice/script.json`, saved as `voice/base-v3/vo-N.wav`. Set `HYPERFRAMES_PYTHON` to `voice\env\python.exe` so it finds kokoro-onnx.

6. Convert them into your voice. Run this from `video-demo/voice`:

   ```powershell
   $env:PYTHONNOUSERSITE = "1"; .\env\python.exe convert.py ..\project\assets\voice-v3 base-v3\vo-1.wav base-v3\vo-2.wav
   ```

   `PYTHONNOUSERSITE=1` matters: without it, packages from your user Python leak in and break the imports.

7. If a line's length changed, update `project/assets/voice-v3/durations.json` and run `node build-v3.mjs` in `project/`. It stops with an error if two lines would overlap; move a start time in its `VO` list. Then run `node mix-v3.mjs` in `voice/` so the music ducks under the new timing.

## 4. Optional: remake the music

Run this from `video-demo/voice`, using the same environment:

```powershell
$env:PYTHONNOUSERSITE = "1"; .\env\python.exe music.py ..\project\assets\bgm\musicgen-raw.wav 30
```

It downloads about 2.4 GB of model files the first time and takes several minutes on CPU. The seed is fixed, so it makes the same clip each time. 

Then build the mixed tracks. Run this from `video-demo/voice`:

```powershell
node mix-v3.mjs
```

It loops the clip to the cut's length and levels it about 21 LU under the narration. It ducks the music under every line, and places each effect 13 dB or more under the voice peak. It prints those numbers so you can check them.

## 5. Optional: re-take the system footage

This needs the ALPR stack: Docker Desktop, the MySQL container, the API and the dashboard, plus the worker environment `.venv-worker`. Start Docker Desktop, then run this from the repository root:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml start
```

Then record a take:

```powershell
fnm exec --using=22 node video-demo/capture/take110.mjs
```

`take110.mjs` records the 110% session: run 1, the whitelist set to *Nonaktif*, run 2, the plate edited, run 3, then the access log. It needs an admin sign-in in its browser window and asks for one if needed. It restores the whitelist entry and the approach line at the end, and checks them. Afterwards, update the video times in `project/build-v3.mjs` from the new `actions.json`. Video time = action time − 0.48 s; boxes × 1.1.

Plug in the charger first. On battery the worker drops frames and misses crossings.
