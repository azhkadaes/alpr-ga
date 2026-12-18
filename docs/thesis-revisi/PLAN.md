# Thesis and UAT revision plan

Decisions agreed in the grill-me session, 19/12/2026.

Edit targets: Drive copies **"thesheesh – revisi"** and **"UAT – revisi"**. The originals stay untouched.
Style rule for every new figure: light mode. Every code figure has inline comments.

| # | Item | Decision | Where in the doc | Needs from you |
|---|------|----------|------------------|----------------|
| 1 | UI screenshots | Claude runs backend and frontend in the cloud container, loads the 23/11 passages (B 1020 ZFN, B 2082 TKE, B 1134 RFW) with clip-frame snapshots, and screenshots in light mode with Playwright. Each component gets a numbered bounding box and a row in a legend table. | Figs 4.19–4.21, plus a component table under each | – |
| 2 | Server specification | Neat table: hardware, then software. Values are measured with the PowerShell command below. | Ch3 Technical Specifications, after Table 3.3 (new Table 3.4; later tables renumber) | Output of the command |
| 3 | Per-class data | No new counts. Add a sentence that references Table 4.1 (split) and Table 4.3 (test instances per class). | Ch4 Data Collection / Dataset Splitting | – |
| 4 | Confidence | Ch2: add an OCR-confidence paragraph to the PaddleOCR section. Ch4: add a table comparing detection confidence (0.25 / track continuation) with OCR confidence (0.70), next to Fig 4.25. | Ch2 PaddleOCR; Ch4 Model and System Integration | – |
| 5 | Whitelist what-ifs | Decision table with one row per branch of `services/passages.py`: active, not registered, inactive, deleted, OCR < 0.70, invalid format, stale crossing (no gate command), no plate / timed out. Each row has a pytest case. Evidence: light-mode test-run screenshot and Log Akses screenshot. | Ch4 Model and System Integration, after Fig 4.25 | – |
| 6 | Code figures | Re-render ~14 code and terminal figures (4.1, 4.5, 4.6, 4.8–4.11, 4.17, 4.18, 4.22–4.28) as light-theme images with line numbers, a file-path header and English best-practice comments. Comments go in the excerpts only; source files are unchanged. | Same figure slots and numbers | – |
| 7 | UAT | Add UAT-04 dense queue, plus recommended cases: low OCR confidence, gate-command expiry, Security Officer cannot edit the whitelist, worker disconnect shown on the monitor, night or low-light. Each gets steps, expected results and empty result rows. | UAT doc §1 table, §4 scenarios | Laptop run with a queue clip, then paste the logs |
| 8 | Descriptive statistics | n, mean, median, SD, min, max, range and % of the 2,000 ms limit, per run and pooled (n = 6). Decision confusion matrix, UAT pass-rate table, light-mode latency strip/box plot with the limit line, UAT outcome bar. Include a small-n caveat. | Ch4 System Performance Evaluation; Results Validation | – |

## PowerShell command for item 2 (run from the repo root on the bench laptop)

```powershell
$c=Get-CimInstance Win32_ComputerSystem;$o=Get-CimInstance Win32_OperatingSystem;$p=Get-CimInstance Win32_Processor;"CPU: $($p.Name) ($($p.NumberOfCores)C/$($p.NumberOfLogicalProcessors)T)";"RAM: {0:N1} GB" -f ($c.TotalPhysicalMemory/1GB);"OS: $($o.Caption) $($o.Version)";Get-PhysicalDisk|%{"Disk: $($_.FriendlyName) $($_.MediaType) {0:N0} GB" -f ($_.Size/1GB)};nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader;docker --version;python --version;node --version;docker compose --env-file docker/.env -f docker/docker-compose.yml exec database mysql --version
```

## Proposed order of work
1. Make the Drive copies.
2. Items 3, 4 and 8: text, tables and charts only.
3. Item 5: write the pytest cases and run them, then add the evidence.
4. Item 1: run the app and take the screenshots.
5. Item 6: re-render the code figures.
6. Item 2: once the command output arrives.
7. Item 7: write the UAT cases now; fill in the results after your laptop run.
