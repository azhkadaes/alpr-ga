# User acceptance checklist

Run this checklist with two signed-in accounts: one Admin and one Security Officer.
Record the application version, migration revision, model version, threshold,
camera, GPU, date, operator, expected result, actual result, and evidence for
every scenario.

| Scenario | Expected result |
| --- | --- |
| Account login | Dashboard opens for a signed-in account. |
| Security Officer permissions | The monitor, access log and whitelist remain readable; whitelist mutations are forbidden. |
| Admin permissions | Whitelist add/edit/delete/toggle succeeds. |
| Role change | `app.cli set-role` revokes the account's sessions; its next login receives the assigned role. |
| Active registered plate | Decision is `Diterima`; one command is issued and the simulator executes it once. |
| Inactive registered plate | Decision is `Ditolak / ENTRY_DISABLED`; no command exists. |
| Unknown valid plate | Decision is `Ditolak / PLATE_NOT_REGISTERED`; no command exists. |
| OCR confidence below threshold | Even for a whitelisted plate, the passage is a recognition failure (`LOW_CONFIDENCE`) with no access decision and no gate command; the monitor and access log show it as _Perlu verifikasi manual_ with the plate read and its confidence. |
| Unconfirmed plate | The passage is a recognition failure (`PLATE_UNREADABLE`, with the unconfirmed reason); manual verification is shown. |
| Plate not found or unreadable | The recognition failure (`NO_PLATE_FOUND` or `PLATE_UNREADABLE`) is stored and shown; no gate command exists. |
| Passage timeout | Five seconds after a passage starts without a confirmed plate or recognition failure, it becomes a timed-out recognition failure (`TIMED_OUT`). |
| Quiet camera | No timeout is created without a started passage. |
| Worker disconnect | Status changes to disconnected after 30 seconds without heartbeat. |
| Network retry | Republishing with the same client passage id creates only one passage. |
| Controller retry | Acknowledgement/execution is idempotent and does not execute twice. |
| Expired controller command | The simulator cannot receive or execute the command. |
| Snapshot authorization | Signed-in users can view it; signed-out users cannot. |
| Access log | Filtering by date range, access decision and plate finds the passage; recognition failures are listed as _Perlu verifikasi manual_ with their reason, and the decision filter finds them; a passage's snapshot opens from its row. |
| Single readable frame | Manual review; no automatic access command. |
| Distinct-frame agreement | Two matching readings belong to the same tracked vehicle; selected evidence matches published confidence and time. |
| Ambiguous vote | Tied plates cannot authorize access. |
| Directional segment | Entry crossing produces one passage; reverse direction and crossing the line extension outside the segment do not. |
| New failure after success | Newest failed passage requires review; earlier authorization is labeled as historical. |
| Runtime blocked | Heartbeat can be online while GPU/model/camera readiness says blocked. |
| Polling independence | Slow secondary data does not delay the 500 ms current passage; partial failure can retry. |
| Hidden/logout races | Hidden pages abort reads; old responses cannot repopulate a cleared session. |
| Container restart | Sessions, passages, snapshots and acknowledged gate commands persist; schema migration completes before API startup. |
| Both GPU engines | Same Windows process executes Torch and Paddle GPU operations; no CPU fallback. |
| Real-footage tracking | Record occlusions, identity switches, missed/duplicate crossings, false authorization and full-denominator latency. |

## Vehicle queue

Run these with several vehicles lined up in the one lane. Use the Arduino gate
(`--gate arduino`) for a full result: the simulated gate shows the order of the
openings but has no distance sensor. The IDs are those of the
[UAT form](uat/UAT_ALPR_OIKN.docx). For every vehicle, record the crossing time,
plate read, access decision, time displayed and gate command status.

| ID | Queue, front to back | Expected result |
| --- | --- | --- |
| UAT-18 | Accepted, accepted; the second crosses while the gate is open for the first | Each has its own plate and one command. The gate closes after the first vehicle, then opens again for the second. |
| UAT-19 | Accepted, rejected, accepted | The rejected vehicle has no command. The officer directs it out of the lane before the third drives up. |
| UAT-20 | Rejected, accepted | The gate stays closed for the first. The officer directs it out before the second crosses the approach line, and the gate then opens once. |
| UAT-21 | Unreadable plate, accepted | The first is _Perlu verifikasi manual_ with no command and never takes the plate behind it. The second is accepted on its own plate. |
| UAT-22 | Two accepted vehicles bumper to bumper, then again with the minimum gap | The access log has two passages with the right plates. With the minimum gap (more than 15 cm on the model gate) the gate closes between them. |
| UAT-23 | A registered plate with its last letters covered | Never _Diterima_ on the partial plate: `PLATE_NOT_REGISTERED` or a recognition failure. The officer compares the snapshot with the vehicle. |

Known limits to record with the results:

- The gate opens for a decision, not for a vehicle it can see. If a rejected or
  unreadable vehicle is in front when the next one is accepted, the gate opens
  in front of it, so the officer must clear it first.
- Without the minimum gap, the second vehicle passes on the first one's opening
  and the gate then opens once more, for up to 15 s. A rejected vehicle next in
  line could enter on it, so the officer must hold it back.
- The gate does not close while its distance sensor gets no echo, and the next
  accepted vehicle's command then waits. The officer clears the sensor.
- A plate without final letters is valid, so the format alone cannot show that a
  reading is cut off.

## Sign-off

The acceptance owner signs the recorded results. Any failed row receives an
issue ID, owner, corrective action, and retest date. Real-model scenarios remain
blocked until trained weights and the frozen validation threshold are available.
