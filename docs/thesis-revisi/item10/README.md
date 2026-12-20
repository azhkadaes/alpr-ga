# New Chapter 4 UI screenshots (20 December 2026)

Figures 4.4 and 4.19 to 4.21 of the thesis, retaken in light mode **without component boxes**. Each
component is explained in the thesis text instead. The live camera view now shows the **phone test clip**
(B 1639 TAD) with the worker's annotation on it.

> **Disclosure for the thesis text.** These screenshots come from a cloud development container that had
> no camera, no models and no GPU. The worker side was played by `../item1/scripts/drive.py`, using the
> worker's own device key and API calls, so the backend made every decision itself.
>
> - **Live view.** The frame is a real frame of `gate test clip-2.mp4` (3.8 s, `frames/phone-passage-2.jpg`).
>   The worker's own `app.worker.annotate.annotate()` drew on it: the approach line (0.2, 0.57)–(0.9, 0.57),
>   calibrated for this clip in `docs/WINDOWS_RUNBOOK.md`, and track #9 labelled as crossed with plate
>   B 1639 TAD. No detector ran here, so the car's box was measured by hand on the frame.
> - **Scored test clip crossings.** The three crossings use the UAT plates and latencies (334, 856 and 591 ms).
> - **Phone clip passages.** The two passages use the decision latencies of the replay in
>   `docs/figures/alpr-gate-approach-replay.png` (333 and 199 ms).
> - **Display acknowledgement.** The script sent it, so a shown latency can differ from its target by a few ms.
> - **Clock.** The screenshots use the real clock (20 Dec 2026).
> - **Owners.** The three test plates have the placeholder owners *Pengguna Uji …*, so that one search
>   (`Pengguna Uji`) shows exactly them in Figure 4.4.
> - **Whitelist.** The other 75 whitelist entries are OIKN's list, from migration `0002_whitelist_nusantara_vehicles.py`.

| File | Figure | Signed in as | What it shows |
| --- | --- | --- | --- |
| `fig-4-4-whitelist-test.png` | 4.4 | Admin | Whitelist searched for the three test plates (two active, one inactive) out of 78 entries |
| `fig-4-19-monitor.png` | 4.19 | Security Officer | Monitor page: live view of the phone clip, current passage B 1639 TAD accepted, daily summary, recent passages |
| `fig-4-20-access-log.png` | 4.20 | Security Officer | Access log with the five passages and the detail of the newest B 1639 TAD passage |
| `fig-4-21-whitelist.png` | 4.21 | Admin | Full whitelist page, first of eight pages |

Reproduce: start the stack (`../uat-run/start.sh`, the stand-in worker `drive.py live` and the simulated
controller), clear the passages and the test plates, then run `scene.py` from `apps/backend` with
`PYTHONPATH=.`. Finally run `shoot.mjs` with `SHOT_OUT` set to this folder.

Figures 4.2 and 4.3 were rebuilt from the earlier figure files with their (a), (b) and (c) labels moved
under each panel: `docs/figures/figure_4_2_test_clip_labels_below.png` and
`docs/figures/figure_4_3_scored_test_clip_labels_below.png`.
