# Gerbang OIKN — Sistem Akses Kendaraan (functional prototype)

Turn the Figma wireframe into a working, polished app: three fully interactive screens, refined dark/light theming, and a data layer shaped so a real ANPR camera endpoint can be plugged in later without rewriting the UI.

Frontend-only for now — no database. Data lives in a single in-app store (seeded demo data, persisted to the browser so refreshes don't wipe your work).

## Screens

**1. Inference Monitor (`/`)**
- Live feed panel with the latest snapshot, bounding box overlay, plate label and confidence.
- Latest inference card: plate in large mono type, OCR + detection confidence bars, inference ID, whitelist match, owner name.
- Access decision panel: large accept/reject state with reason text ("Pelat tidak terdaftar", "Confidence di bawah ambang batas").
- Today's stats row: total scans, rejected, average latency.
- "Simulasi Scan" control: fires a synthetic inference event through the exact same pipeline a real camera would use — so the whole flow (decide → log → update stats) is genuinely functional, not static.
- Recent events strip so the monitor feels live.

**2. Log Akses (`/logs`)**
- Full table of every decision, newest first, fed by real events from the pipeline.
- Working search (plate), filter by decision (Semua / Diterima / Ditolak), date-range filter, sortable columns.
- Pagination, row count, CSV export.
- Clicking a row opens a detail drawer: snapshot, confidences, whitelist check, response time.
- Empty and no-results states.

**3. Whitelist Kendaraan (`/whitelist`)**
- Stats: total, aktif, nonaktif.
- Table with search, sort, status toggle, edit, delete — all working and persisted.
- Add/Edit in an accessible dialog with validation: required fields, Indonesian plate-format check, duplicate-plate rejection.
- Delete goes through a confirmation dialog naming the plate.
- Toast feedback on every mutation, with undo on delete.

## Making it API-ready

The decision logic lives in one module (`src/lib/anpr/`), separate from the UI:

- `evaluateInference(event, whitelist)` → returns the access decision, reason, and a log record. This is the whole business rule in one testable function.
- A typed `InferenceEvent` payload matching what an edge device would POST (plate, confidenceOcr, confidenceDetection, snapshot URL, camera ID, timestamp).
- A store interface (`listWhitelist`, `appendLog`, `pushEvent`) backed today by local storage.

When you're ready for hardware, the change is: add a `POST /api/public/inference` route that validates the same payload, calls the same `evaluateInference`, and swap the store's backing from local storage to the database. No UI changes. I'll leave the payload contract documented in the repo so your Python/edge script can be written against it now.

## Design & UX

- Dark theme refined from the wireframe (deep navy control-room palette) plus a matching light theme, toggled in the top bar and remembered.
- All colors become semantic tokens in `src/styles.css` — no hardcoded hex in components — so both themes stay consistent.
- Readability fixes over the wireframe: base body text moves up from 10–12px to 13–14px, muted greys lifted to meet WCAG AA contrast, more generous row height and padding, clearer table hierarchy.
- Status is never color-only — every accept/reject and active/inactive state carries an icon and a word.
- Plate numbers and metrics in a mono face; UI text in a clean sans.
- Sidebar collapses on tablet, becomes a bottom/hamburger nav on mobile; tables become stacked cards on small screens.
- Keyboard and screen-reader support: focus rings, labelled icon buttons, dialogs via accessible primitives, Esc to close.
- Restrained motion: value transitions and a subtle pulse on a new inference event.
- Copy stays Bahasa Indonesia with English technical terms (Confidence OCR, Inference ID, Latency).

## Technical notes

- TanStack Router file routes: `/`, `/logs`, `/whitelist`, sharing a layout with sidebar + top bar.
- shadcn/ui primitives (dialog, table, select, toast/sonner, tabs, badge, drawer) instead of hand-rolled widgets.
- State via a small React context store + `localStorage` persistence; swapping to a backend later touches only that module.
- Snapshot images use the wireframe's remote demo images; no binaries copied into the repo.
- Per-route head metadata (title/description/OG) for each of the three pages.
