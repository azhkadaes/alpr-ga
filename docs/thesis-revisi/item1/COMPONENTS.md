> **Disclosure for the thesis text.** These screenshots were produced in a cloud container with no models or GPU. Passages were sent through the worker API by a script, the worker status "Model GPU siap" was reported by a heartbeat script, the clock was set to 23/11/2026 with faketime, and display acknowledgement was sent by the script, so the latencies shown (332/854/595 ms) approximate the UAT values (334/856/591 ms) without being them. The decisions themselves were made by the real backend. Describe Figures 4.19–4.21 and 4.28 as illustrations of the interface reproducing the UAT data, not as captures of the 23/11/2026 run.

# Item 1: component legends for Figures 4.19–4.21 and the whitelist-outcome evidence

The numbers match the numbered red boxes on the annotated images in this folder. Each box was taken from the
DOM bounding rectangle of the component (`scripts/shoot.mjs`), not placed by hand. All screenshots are in
light mode at 1440 × 900 CSS px with a device scale factor of 2 (2880 px wide).

The header components (1–7) are common to every page; they are repeated in each table so that each figure
can be read on its own.

## Figure 4.19: Passage monitor page (*Monitor Perlintasan*)

File: `fig-4-19-monitor.png` (raw: `fig-4-19-monitor-raw.png`). Signed in as the Security Officer.

| No. | Component | Description |
| --- | --- | --- |
| 1 | Application name | The application name, *Gerbang OIKN*, is displayed at the left of the header and returns the user to the passage monitor when selected. |
| 2 | Main navigation | The navigation bar provides access to the three pages of the application, *Monitor*, *Log Akses* and *Whitelist*, and underlines the page that is currently open. |
| 3 | System status | The status indicator reports whether the dashboard is receiving data and whether the inference worker is ready; here it shows *Model GPU siap*, meaning that the worker is online and its models are loaded. |
| 4 | Clock | The clock displays the current local time (WITA), against which the officer can relate the crossing times of the passages. |
| 5 | Signed-in account | The account label shows the user name and the role of the signed-in user, here *petugas · Petugas Keamanan*. |
| 6 | Theme toggle | The theme button switches the dashboard between light and dark mode and stores the choice in the browser. |
| 7 | Sign-out button | The sign-out button (*Keluar*) ends the user's session. |
| 8 | Live camera view | The live view presents the latest annotated frame from the inference worker, with the approach line, the tracked vehicles and their plate readings drawn on it, so that the officer can observe the gate in real time. |
| 9 | Live indicator | The badge *Langsung · Klip video · CAM-01* confirms that the frame is current and states the camera source and the camera being read. |
| 10 | Current passage | The current-passage card shows the access decision of the newest passage (*Akses Ditolak*), its confirmed plate, the owner and reason, and the state of the gate, so that the officer can respond to the vehicle at the gate without opening another page. |
| 11 | Daily summary | The summary (*Ringkasan hari ini*) reports the day's total passages, rejected and accepted passages, and the average passage latency. |
| 12 | Recent passages | The list (*Perlintasan terbaru*) shows the most recent passages, newest first, each with its crossing time, plate, access decision, owner and gate state; selecting a card opens the passage detail. |

**Suggested caption.** Figure 4.19 Passage monitor page (*Monitor Perlintasan*) as seen by the Security
Officer after the three UAT crossings of 23 November 2026, with its components numbered.

## Figure 4.20: Access log page (*Log Akses*)

File: `fig-4-20-access-log.png` (raw: `fig-4-20-access-log-raw.png`). Signed in as the Security Officer, with the
passage of B 1020 ZFN selected.

| No. | Component | Description |
| --- | --- | --- |
| 1 | Application name | The application name, *Gerbang OIKN*, is displayed at the left of the header and returns the user to the passage monitor when selected. |
| 2 | Main navigation | The navigation bar provides access to *Monitor*, *Log Akses* and *Whitelist*; *Log Akses* is underlined as the open page. |
| 3 | System status | The status indicator reports the readiness of the inference worker (*Model GPU siap*) on every page, so that a disconnected worker is noticed while the officer reviews the log. |
| 4 | Clock | The clock displays the current local time (WITA). |
| 5 | Signed-in account | The account label shows the signed-in user and role (*petugas · Petugas Keamanan*). |
| 6 | Theme toggle | The theme button switches between light and dark mode. |
| 7 | Sign-out button | The sign-out button (*Keluar*) ends the session. |
| 8 | Page title | The title *Log Akses* and its summary (*Riwayat perlintasan dan keputusan akses gerbang*) identify the page as the history of passages and access decisions. |
| 9 | Plate or owner search | The search field (*Cari pelat / pemilik*) filters the log by part of a confirmed plate or of an owner's name. |
| 10 | Access decision filter | The drop-down list (*Keputusan akses*) restricts the log to *Diterima*, *Ditolak* or *Perlu verifikasi manual* passages, or shows all of them (*Semua*). |
| 11 | Date range filter | The date range picker (*Rentang tanggal*) limits the log to passages that crossed the approach line within the selected days. |
| 12 | Sortable column headers | The column headers *Waktu*, *Pelat*, *Confidence OCR* and *Latensi* sort the log in ascending or descending order; the arrow marks the active sort. |
| 13 | Passage rows | Each row presents one passage with its crossing time, confirmed plate and owner (or *Tidak terdaftar*), OCR confidence, access decision and passage latency; selecting a row opens its detail. |
| 14 | Row count | The counter (*1–3 dari 3 perlintasan*) states which passages of the filtered result are shown. |
| 15 | Passage detail | The detail panel (*Detail perlintasan*) lists the full record of the selected passage, including the decision reason (*Pelat terdaftar dan aktif*), the gate state (*Gerbang dibuka*), both confidence values, the number of agreeing readings, the passage latency, the camera and the passage ID. |
| 16 | Passage snapshot | The snapshot is the camera frame stored for the passage, which the officer uses to verify the decision visually. |

**Suggested caption.** Figure 4.20 Access log page (*Log Akses*) with the three UAT passages and the detail
of the accepted passage B 1020 ZFN, with its components numbered.

## Figure 4.21: Vehicle whitelist page (*Whitelist Kendaraan*)

File: `fig-4-21-whitelist.png` (raw: `fig-4-21-whitelist-raw.png`). Signed in as the Administrator, on the last
page of the whitelist.

| No. | Component | Description |
| --- | --- | --- |
| 1 | Application name | The application name, *Gerbang OIKN*, is displayed at the left of the header and returns the user to the passage monitor when selected. |
| 2 | Main navigation | The navigation bar provides access to *Monitor*, *Log Akses* and *Whitelist*; *Whitelist* is underlined as the open page. |
| 3 | System status | The status indicator reports the readiness of the inference worker (*Model GPU siap*). |
| 4 | Clock | The clock displays the current local time (WITA). |
| 5 | Signed-in account | The account label shows the signed-in user and role (*admin · Admin*); only this role may change the whitelist. |
| 6 | Theme toggle | The theme button switches between light and dark mode. |
| 7 | Sign-out button | The sign-out button (*Keluar*) ends the session. |
| 8 | Page title and summary | The title *Whitelist Kendaraan* is accompanied by a summary of the registered vehicles, here *77 kendaraan: 76 aktif, 1 nonaktif*. |
| 9 | Add vehicle button | The button *Tambah Kendaraan* opens the form in which the Administrator registers a new plate with its owner, note and status. |
| 10 | Search | The search field (*Cari pelat atau pemilik*) filters the whitelist by plate or owner name. |
| 11 | Table header | The column headers name the fields of each entry: *Nomor Pelat*, *Nama Pemilik*, *Catatan*, *Status* and *Aksi*. |
| 12 | Whitelist rows | Each row presents one registered vehicle with its plate, owner, note, status and actions; the rows shown include OIKN operational vehicles (KT plates) and the UAT test vehicles B 1020 ZFN (active) and B 1134 RFW (inactive). |
| 13 | Status toggle | The status button (*Aktif* / *Nonaktif*) enables or disables an entry in one action; a disabled entry is still recognised but is rejected with the reason ENTRY_DISABLED. |
| 14 | Edit and delete actions | The pencil icon opens the entry for editing and the bin icon deletes it after confirmation; a deleted entry no longer matches any plate. |
| 15 | Row count | The counter (*71–77 dari 77 kendaraan*) states which entries of the whitelist are shown. |
| 16 | Pagination | The pagination control (*Sebelumnya*, page numbers, *Berikutnya*) moves between pages of ten entries. |

**Suggested caption.** Figure 4.21 Vehicle whitelist page (*Whitelist Kendaraan*) as seen by the Administrator,
showing OIKN vehicles and the UAT test vehicles, with its components numbered.

## Evidence: one passage for each whitelist outcome

File: `evidence-whitelist-outcomes.png` (raw: `evidence-whitelist-outcomes-raw.png`). Access log as seen by the
Security Officer; each box covers the plate/owner cell through the access-decision cell of one row, and the
detail panel shows the stale crossing (row 5).

| No. | Plate | Branch in `services/passages.py` | What the access log shows |
| --- | --- | --- | --- |
| 1 | — | Passage started but never closed by the worker; expired by the maintenance tick after `passage_timeout_seconds` (5 s): status `expired`, failure type TIMED_OUT | *Tanpa pelat*, *Batas waktu pemrosesan terlampaui.*, *Perlu verifikasi manual*, no latency |
| 2 | — | Recognition failure reported by the worker (NO_PLATE_FOUND) | *Tanpa pelat*, *Pelat tidak ditemukan pada kendaraan.*, *Perlu verifikasi manual*, no latency |
| 3 | KT 1532 HD | Confirmed plate read with OCR confidence 0.55, below the 0.70 threshold: status `failed`, failure type LOW_CONFIDENCE, no access decision | The plate is kept, with *Keyakinan pembacaan pelat KT 1532 HD (55%) di bawah ambang batas.* and *Perlu verifikasi manual* |
| 4 | KT 1847 AB | Whitelist entry soft-deleted before the passage; the lookup excludes deleted rows, so `decide_access(None)` returns PLATE_NOT_REGISTERED | *Tidak terdaftar*, *Ditolak*, 565 ms |
| 5 | KT 1621 DA | Active entry (WHITELIST_MATCH), but the crossing was about 14 s older than the decision, beyond `gate_command_ttl_seconds` (10 s), so no gate command is issued | *Dimas Prasetyo*, *Diterima*, 14 418 ms; the detail shows *Gerbang: Tanpa perintah gerbang* |
| 6 | B 1134 RFW | Entry registered with status inactive: ENTRY_DISABLED | *Hendra Wijaya*, *Ditolak*, 595 ms |
| 7 | B 2082 TKE | No whitelist entry: PLATE_NOT_REGISTERED | *Tidak terdaftar*, *Ditolak*, 854 ms |
| 8 | B 1020 ZFN | Active entry: WHITELIST_MATCH, gate command issued and executed by the simulated gate controller | *Rizky Pratama*, *Diterima*, 332 ms |
| 9 | (detail of row 5) | Decision reason | *Pelat terdaftar dan aktif* |
| 10 | (detail of row 5) | Gate state | *Tanpa perintah gerbang*: the access decision is *Diterima*, yet no gate command exists |
| 11 | (detail of row 5) | Passage latency | 14 418 ms, which reflects the delayed crossing |

**Suggested caption.** Figure 4.xx Access log (*Log Akses*) showing one passage for each outcome of the
whitelist decision: accepted, not registered, inactive, deleted entry, OCR confidence below the threshold,
accepted without a gate command because the crossing was stale, no plate found, and timed out.

## How the data was produced

- The backend (FastAPI, Alembic head, MariaDB 10.11 in the container in place of MySQL 8.4) ran under
  libfaketime, so that its clock read 23 November 2026 from 10:38 WITA. The browser clock was set to the same
  time with Playwright.
- The accounts `admin` (Administrator) and `petugas` (Security Officer), camera CAM-01 with its approach line,
  and the device keys for `worker-01` and `controller-01` were created with `python -m app.cli`.
- The 75 OIKN whitelist entries come from migration 0002. The entries B 1020 ZFN (active), B 1134 RFW (inactive),
  KT 1621 DA (active) and KT 1847 AB (then deleted) were added through the whitelist API as the Administrator.
- No models ran. `scripts/drive.py` published each passage through the worker API with the worker's device key
  (start, snapshot, then confirmed plate or recognition failure), so every access decision was made by the
  backend. The snapshots and the live frame are frames of the scored test clip
  (`presentation/deck/img/frame-*.jpg`); the live frame was drawn with the worker's own `annotate()`.
- The worker heartbeat reported runtime READY with GPU, as the real worker did on the bench laptop.
- The gate command for B 1020 ZFN was carried out by the repo's simulated gate controller
  (`python -m app.worker.controller --gate simulated`).
- The passage latency ends when the dashboard reports the decision as displayed. The script made that call as
  the Security Officer at the target time after the crossing. The resulting latencies are 332, 854 and 595 ms,
  against the 334, 856 and 591 ms of the first bench run.
