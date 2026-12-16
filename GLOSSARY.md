# Gerbang OIKN ALPR

A one-lane vehicle gate that reads number plates from a CCTV camera and decides whether each vehicle may enter, based on a whitelist. Indonesian terms from the thesis are given in brackets.

## Passages

**Passage** (_lintasan_):
One vehicle crossing the approach line, from its first frame to its access decision or recognition failure.
_Avoid_: Event, detection, inference, record

**Approach line**:
The virtual line in the camera view; crossing it in the entry direction creates a passage.
_Avoid_: Trigger line, virtual loop

**Plate reading**:
The plate text and confidence read from one frame of a passage.
_Avoid_: Inference, OCR result

**Confirmed plate**:
The plate text that two plate readings from different frames of the same passage agree on.
_Avoid_: Final plate, consensus

**Passage latency**:
The time from the frame in which a passage's vehicle crosses the approach line to the dashboard showing its access decision.
_Avoid_: Response time, end-to-end time, processing time

**Recognition failure**:
A passage with no confirmed plate, or whose confirmed plate was read with too little confidence; the security officer handles it manually.
_Avoid_: Inference failure, error event

**Camera source**:
Where the worker reads the camera from: the recorded gate clip, the NVR's live stream or a webcam attached to the worker's computer. It is chosen with the `camera-source` command.
_Avoid_: Input, feed, stream (for the choice itself)

## Access

**Whitelist entry**:
A registered plate with its owner's name and whether it is active.
_Avoid_: Registration, allowed plate

**Access decision** (_keputusan akses_):
_Diterima_ (accepted) or _Ditolak_ (rejected) for a passage's confidently read confirmed plate, with one reason: whitelist match, plate not registered, or entry disabled.
_Avoid_: Verdict, result

**Access log** (_log akses_):
The history of passages and their access decisions.
_Avoid_: Logs, audit trail, records

**Gate command**:
Permission to open the gate for one accepted passage, which the gate acknowledges and carries out. It waits while the gate is still open for an earlier passage.
_Avoid_: Open signal, gate event

## People

**Admin** (_Admin Sistem_):
A user who manages the whitelist and can do everything a security officer can.
_Avoid_: Administrator, superuser

**Security Officer** (_Petugas Keamanan_):
A user who monitors passages and handles recognition failures, without changing the whitelist.
_Avoid_: Operator, guard, satpam
