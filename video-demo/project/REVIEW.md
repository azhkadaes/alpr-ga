# Review · v3 (storyboard v3.1)

`hyperframes check` on the standalone cut (99.5 s): lint has no errors. Runtime, layout, contrast and audio pass. The deck cut (`node build-v3.mjs deck`) uses the same scene code.

## Warnings kept on purpose

- **`nested_media_start_basis_ambiguous`** on the second and later clips in `s-tour`, `s-wloff` and `s-log`. Their start times are local to the scene, which is intended.
- **`text_below_floor`** on the source tags (20 px), the log insets (18–22 px) and the result sub-lines (24 px). The floor is set for phones. These label or evidence the footage; captions are 33 px and headings 44–96 px.
- **`line_unread`** on some monitor-tour chip captions (about 1–1.5 s each). They follow the narration, which names each chip as its outline appears.
- **`first_frame_empty`**: the title builds from an empty frame on purpose.

## Frames checked

Standalone: 2.5, 13.6, 16.6, 21.6, 24.2, 27.4, 35.5, 42.6, 43.6, 44.8, 46.6, 46.9, 52.7, 58.2, 65.6, 71.2, 77.6, 81.8, 86.5, 93.5 and 99.25 s. Deck: 1.5, 5.5, 10.5, 15.6, 19.5, 21, 23.5, 26.5, 29.8, 35.5, 40.5 and 44.75 s.

- Every neon outline sits on its chip: plate, OCR and Deteksi bars, *Pembacaan cocok*, *Pemilik terdaftar*, *Eksekusi gerbang*, latency, decision card, counters, *Perlintasan sebelumnya*, *Aktivitas Terkini*, the whitelist status chip, the plate field, the access-log decision column, the detail sheets' reason boxes and the decision filter.
- Privacy: the whitelist is already filtered to the three demo rows in the first frame used (52.9 s and 103.2 s of the recording); the access log shows only demo passages and text-only failure rows. The gate clip's driver is never shown face-on: the plate scene ends at 21.0 s of `annotated-run1.mp4`.
- *Perlintasan sebelumnya* (#1750) is real: the monitor shows it for half a second (33.17–33.67 s) while #1751 is being read. That half second plays at 0.17× so it can be read. The deck tour plays it at 0.25×. The scroll before it plays at 1.6× in the deck.
- The chip tour on the current-passage card plays at 0.36×: the card does not change in that time, and the slowed live camera is only visible at the left edge.

## Sound (standalone only)

- Twelve narration lines in the user's cloned voice, none overlapping (`assets/voice-v3/placement.json`).
- The music bed and the effects are pre-mixed by `../voice/mix-v3.mjs` so they stay under the voice:
  - music about 21 LU under the narration while it speaks, sidechain-ducked further under each line;
  - every effect peak 13 dB or more under the voice peak.
- All three tracks play at +6 dB in the composition (data-volume 2), which keeps that balance and brings the mix to about −16 LUFS.
- Cues: whooshes on four seams, a low hit on the punch-in, soft clicks on the ten cursor clicks, a chime on *Diterima*, beeps on the two *Ditolak* decisions and a soft two-note alert (synthesised in `mix-v3.mjs`) on *Perlu verifikasi manual*.
