Based on your runbook, you only need to **switch the camera source and start the real inference worker**. You don't need to restart Docker, API, or the frontend if they're already running.

Below is a command cheat sheet for PowerShell.

# **1. Start ALPR inference**

First, open PowerShell at your repository root.

Make sure Docker Desktop and the application containers are running:

```
docker compose --env-file docker/.env -f docker/docker-compose.yml up -d
```

Then open a new PowerShell terminal and start the inference worker:

```
cd apps/backend
..\..\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real --show
```

- `--adapter real`: Uses YOLO vehicle detection, YOLO plate detection, and PaddleOCR.
- `--show`: Opens the annotated inference window.
- Press `q` or close the window to stop inference.

If you don't need the annotated window, remove `--show`.

# **2. Select your inference source**

Run these commands from the **repository root**, using the terminal where you define `alpr`.

If using Docker Compose, define this function first:

```
function alpr { docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m @args }
```

**A. Video clip**

Default

```
alpr app.cli camera-source --camera-source clip
```

Start inference:

```
cd apps/backend
..\..\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real --show
```

The clip loops continuously, behaving like a live camera.

To play it only once:

```
..\..\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real --play-once --show
```

**B. Webcam**

First, make sure `apps/backend/.env` contains:

```
WEBCAM_SOURCE=0
```

Then select webcam:

```
alpr app.cli camera-source --camera-source webcam
```

Start inference:

```
cd apps/backend
..\..\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real --show
```

Notes:

- `0` is usually the built-in webcam.
- `1` is usually an external USB webcam.
- Close Windows Camera, Teams, or other applications using the webcam.

  **C. NVR / CCTV**

  First, configure `apps/backend/.env`:

```
NVR_SOURCE=rtsp://user:password@192.168.1.64:554/Streaming/Channels/101
```

Replace the credentials and address with your NVR details.

Select NVR:

```
alpr app.cli camera-source --camera-source nvr
```

Start inference:

```
cd apps/backend
..\..\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real --show
```

Notes:

- Your laptop must be on the same network as the NVR.
- Test the RTSP URL through VLC first.
- For Hikvision, `101` is channel 1 main stream; `102` is channel 1 sub-stream.

# **3. Configure the approach line**

Each camera has its own scene, so you should calibrate its virtual line separately.

Run from the repository root:

**Video clip (stand-in):**

```
alpr app.cli camera-config --camera-id CAM-01 --line 0.1 0.65 0.85 0.65 --direction negative_to_positive
```

**Webcam (example):**

```
alpr app.cli camera-config --camera-source webcam --line 0.1 0.5 0.9 0.5 --direction negative_to_positive
```

**NVR (example):**

```
alpr app.cli camera-config --camera-source nvr --line X1 Y1 X2 Y2 --direction negative_to_positive
```

Replace `X1 Y1 X2 Y2` with your calibrated normalized coordinates (0–1).

The worker picks up updated camera configurations while running, within approximately 2 seconds.

# **4. Quick reference**


| Action                 | Command                                                            |
| ---------------------- | ------------------------------------------------------------------ |
| Start inference        | `python -m [app.worker.run](http://app.worker.run) --adapter real` |
| Show annotated view    | Add `--show`                                                       |
| Record annotated video | Add `--record output.mp4`                                          |
| Play clip once         | Add `--play-once`                                                  |
| Stop inference         | `Ctrl+C`                                                           |
| Select clip            | `camera-source --camera-source clip`                               |
| Select webcam          | `camera-source --camera-source webcam`                             |
| Select NVR             | `camera-source --camera-source nvr`                                |


**Important:** `--play-once` always plays the clip, regardless of the selected camera source. Do not use it for webcam or NVR inference.

# **5. Things to remember**

- Models load once when the worker starts (approximately 20–30 seconds in the normal workflow).
- Changing `.env` requires restarting the worker.
- Switching between configured sources does not require reloading models; the worker follows the selected source within approximately 2 seconds.
- The API and containers must be running because the worker publishes inference results and annotated frames to the API.
- Keep the Monitor Perlintasan page open to see live detections and access decisions.

Pasted text(20261209-062509).txt

Pasted text(20261209-062509).txt

Pasted text(20261209-062509).txt

**My recommended everyday workflow:** Start Docker once, select your source, then run the real worker with `--show`. When you want to test another camera, switch the source without restarting the worker (unless you edited `.env`).