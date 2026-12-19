# Container UAT run, 19 December 2026 (UAT-05 to UAT-08)

> **Disclosure.** These runs were made in a cloud development container, not on the bench laptop, with no
> camera, models or GPU. The worker side was played by `../item1/scripts/drive.py`: it calls the worker API
> with the worker's own device key, and its heartbeat reports "Model GPU siap". The gate controller was the
> repository's own simulated controller (`app.worker.controller --gate simulated`). Every decision, gate
> command status, permission check and worker status was produced by the real backend (MariaDB 10.11 here,
> MySQL 8.4 on the bench). UAT-04 (dense queue) and UAT-09 (night footage) need the real worker and footage
> and were **not** run here.

Reproduce: `bash start.sh`, then from `apps/backend`: `. ../../docs/thesis-revisi/uat-run/env.sh &&
PYTHONPATH=. $ITEM1_VENV/bin/python ../../docs/thesis-revisi/uat-run/run_uat.py 05 06 07 08`.
Measured values are in `results.json`; times on the screenshots are WITA (UTC+8).

| Scenario | What was done | Observed | Result | Evidence |
| --- | --- | --- | --- | --- |
| UAT-05 | Active plate KT 1905 UA published with OCR confidence 0.55 | Recognition failure LOW_CONFIDENCE, "Perlu verifikasi manual", "Keyakinan pembacaan pelat KT 1905 UA (55%) di bawah ambang batas", no decision, no gate command ("Gerbang tidak dibuka") | Pass | uat-05-monitor.png, uat-05-access-log.png |
| UAT-06 | Controller stopped; active plate KT 1906 UA accepted | Decision Diterima, gate command issued; after 13 s "expired" ("Perintah gerbang kedaluwarsa"); controller restarted, ran 6 s, showed the outcome on its display and made no opening; command still expired | Pass | uat-06-access-log.png |
| UAT-07 | Officer session: add, edit, deactivate, delete through the API; whitelist page opened as officer | All four requests 403 FORBIDDEN "Administrator permission required"; entry unchanged; page shows no Tambah Kendaraan button and no edit or delete actions | Pass | uat-07-officer-whitelist.png |
| UAT-08 | Worker heartbeat stopped, then restarted | "Model GPU siap" → "Worker terputus" 26.9 s after the stop (stale timeout 30 s after the last heartbeat, sent every 5 s); back to "Model GPU siap" 0.5 s after restart | Pass | uat-08-1-ready.png, uat-08-2-disconnected.png, uat-08-3-restored.png |
