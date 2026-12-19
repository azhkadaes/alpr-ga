# Text for items 3, 4 and 7

Final numbering, used everywhere below. Ch3: new Table 3.4 is the server spec, so the old 3.4 and 3.5 become 3.5 and 3.6. Ch4 tables: 4.4 Confidence (new), 4.5 Whitelist decision (new), 4.6 Scored Passage Results (was 4.4), 4.7 Results of the Two Bench Runs (was 4.5), 4.8–4.10 descriptive statistics (new), 4.11 and 4.12 (were 4.6 and 4.7). Ch4 figures: 4.27 pytest run (new), 4.28 Log Akses outcomes (new), 4.29–4.31 (were 4.27–4.29), 4.32 latency distribution (new), 4.33 UAT outcomes (new), 4.34 Prototype handover (was 4.30).

## Item 3: Data Collection, sentence added to the vehicle image archive paragraph (after Figure 4.1 text)

> The number of images in each subset is reported in Table 4.1, and the number of labeled vehicles per class (car, motorcycle, truck and bus) in the reference test subset is reported in Table 4.3, where it is presented together with the detection scores of each class.

## Item 4a: Chapter 2, new paragraph at the end of the "PaddleOCR" section

> Alongside each recognized text string, the PaddleOCR recognition model returns a confidence score between 0 and 1 that expresses how certain the model is about the characters it has read (PaddleOCR, 2026). This OCR confidence differs from the detection confidence explained in the section on object detection evaluation metrics. Detection confidence states how certain a detector is that a bounding box contains an object of a given class, so it concerns *where* an object is. OCR confidence states how certain the recognizer is about the characters inside a region that has already been located, so it concerns *what* the text says. A license plate can therefore be located with high detection confidence while its characters are read with low OCR confidence, for example when the plate is blurred, dirty, partly covered or seen at a steep angle. For this reason, an ALPR system usually applies two separate thresholds: a detection threshold, which decides whether a region is processed at all, and an OCR threshold, which decides whether a reading is reliable enough to act on.

## Item 4b: Chapter 4 "Model and System Integration", after the paragraph that starts "After a plate is confirmed, the API first compares its OCR confidence..."

> The prototype therefore relies on two kinds of confidence score, which are applied at different points and serve different purposes, as summarized in Table 4.4. The detection confidence comes from the two YOLOv11 detectors and filters the boxes before any text is read: vehicle tracks start at 0.25 and may continue down to 0.10, and plates are detected at 0.25. When a vehicle has several plate candidates, the one with the highest detection confidence is read. The OCR confidence comes from the PaddleOCR recognizer. Because a plate may be read as several text pieces, the confidence of a plate reading is the lowest score among the pieces that form it, so a single uncertain piece lowers the whole reading. Among the confirmed readings of a passage, the one with the highest OCR confidence is sent to the API. The API then compares this value with the threshold of 0.70. A reading below the threshold is not used for an access decision; the passage is recorded as a recognition failure of type LOW_CONFIDENCE so that the Security Officer can handle the vehicle manually.

**Table 4.4 Detection Confidence and OCR Confidence in the Prototype**

| Aspect | Detection confidence | OCR confidence |
|---|---|---|
| Produced by | YOLOv11 vehicle detector and plate detector | PaddleOCR PP-OCRv5 text recognizer |
| What it measures | How certain the detector is that a box contains a vehicle or a plate | How certain the recognizer is about the characters read on the plate |
| Value for one reading | Score of the detected box; the most confident plate box of a vehicle is read | Lowest score among the text pieces that make up the plate |
| Threshold | Vehicle: 0.25 to start a track, 0.10 to continue it; plate: 0.25 | 0.70 |
| Where it is applied | ALPR worker, before tracking and reading | Backend API, before the whitelist lookup |
| Below the threshold | The box is ignored, so no passage or reading is produced from it | The passage becomes a LOW_CONFIDENCE recognition failure; no access decision and no gate command |
| Configuration | `VEHICLE_DETECTION_CONFIDENCE_THRESHOLD`, `PLATE_DETECTION_CONFIDENCE_THRESHOLD` (worker settings) | `OCR_CONFIDENCE_THRESHOLD` (backend settings) |
| Stored with the passage | `confidence_detection` | `confidence_ocr` and `confidence_threshold` |

## Item 7: UAT doc, new scenarios

Rows added to the §1 scope table:

| ID | Condition | Footage | Expected decision | Gate |
|---|---|---|---|---|
| UAT-04 | Dense queue: at least 3 cars crossing within about 2 s of each other, short gaps between bumpers | Queue clip (to be recorded or chosen) | One passage per car, each with its own correct decision | Opens only for the active plates, in crossing order |
| UAT-05 | Low OCR confidence | Clip with a blurred or angled plate, or simulated worker with `--confidence 0.55` | Recognition failure, LOW_CONFIDENCE | Stays closed |
| UAT-06 | Gate command not carried out in time | Simulated controller stopped, active plate | Diterima; command shown as expired (*Perintah gerbang kedaluwarsa*) | Stays closed |
| UAT-07 | Security Officer tries to change the whitelist | – | Edit, add and delete are refused (403); controls hidden | – |
| UAT-08 | Worker disconnected during operation | Stop the worker | Monitor shows the worker as disconnected within the stale timeout (record the exact label shown) | – |
| UAT-09 | Night or low light | Night clip or NVR at night | Same decisions as by day for readable plates; unreadable plates become recognition failures | As by day |

### UAT-04 Dense queue of vehicles is processed one by one
Vehicle: at least three cars, front to back, crossing the approach line within about 2 s. Whitelist: first and third active, second not registered (or whatever mix the clip allows; record it).
Objective: show that when cars follow each other closely, every car gets its own passage, its own plate and its own decision, and the gate opens only for the accepted ones.
Steps: set `CCTV_SOURCE` to the queue clip, calibrate the approach line, add the plates, play the clip once with the monitor in front, then copy each passage from Log Akses.
Expected result:
- The number of passages equals the number of cars that cross the line, with no duplicate and no merged passage.
- Each passage shows the plate of its own car (no swapped plates between neighbours) and its own snapshot.
- Decisions follow the whitelist state of each plate. Gate commands are issued only for accepted passages, and in crossing order.
- Each decision is shown within 2,000 ms of its own crossing.
Result:

| Car | Plate read | Decision and reason shown | Gate command | Latency (ms) | Pass / Fail | Evidence and tester |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

### UAT-05 Low-confidence reading goes to the officer
Expected: the monitor shows the passage as a recognition failure (*Keyakinan pembacaan pelat di bawah ambang batas*) with the plate that was read, so the officer can check the vehicle; no Diterima or Ditolak decision and no gate command.

### UAT-06 Expired gate command does not open the gate
Expected: the decision is Diterima, but the gate command expires after its validity period and is shown as expired; the gate does not open later.

### UAT-07 Security Officer cannot change the whitelist
Expected: signed in as officer, the add, edit, delete and status controls are not available, and direct API requests are refused with 403 Forbidden.

### UAT-08 Worker disconnection is visible on the monitor
Expected: after the worker stops, the monitor's worker status changes to disconnected within the stale timeout, and returns to online when the worker is restarted.

### UAT-09 Night or low-light footage
Expected: readable plates get the same decisions as in daylight; unreadable plates become recognition failures and are never accepted.

Each scenario uses the same result table as UAT-01 to UAT-03 (Plate read | Decision and reason shown | Gate command | Latency | Pass / Fail | Evidence and tester), left empty until the laptop run.
