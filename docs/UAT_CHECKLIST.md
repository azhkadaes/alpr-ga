# User acceptance checklist

Run this checklist with two signed-in accounts: one Admin and one Security Officer.
Record the application version, migration revision, model version, threshold,
camera, GPU, date, operator, expected result, actual result, and evidence for
every scenario.

| Scenario | Expected result |
| --- | --- |
| Account login | Dashboard opens for a signed-in account. |
| Security Officer permissions | Monitoring/logs/whitelist remain readable; whitelist mutations, account/device management, and demo controls are forbidden. |
| Admin permissions | Whitelist add/edit/delete/toggle succeeds; Admin manages accounts/devices. |
| Role change | Updated account sessions are revoked; its next login receives the assigned role. |
| Active registered plate | Decision is `Diterima`; one command is issued and the simulator executes it once. |
| Inactive registered plate | Decision is `Ditolak / ENTRY_DISABLED`; no command exists. |
| Unknown valid plate | Decision is `Ditolak / PLATE_NOT_REGISTERED`; no command exists. |
| OCR confidence below threshold | Decision is `Ditolak / LOW_CONFIDENCE`; no command exists. |
| Invalid plate result | The worker records `INVALID_RESULT`; manual verification is shown. |
| Detection or OCR failure | The failure is stored and shown; no access authorization exists. |
| Detection timeout | Five seconds after detection start, `WORKER_TIMEOUT` is shown. |
| Quiet camera | No timeout is created without a detection-start event. |
| Worker disconnect | Status changes to disconnected after 30 seconds without heartbeat. |
| Network retry | Reusing event and idempotency IDs creates only one inference and access log. |
| Controller retry | Acknowledgement/execution is idempotent and does not execute twice. |
| Expired controller command | The simulator cannot receive or execute the command. |
| Snapshot authorization | Signed-in users can view it; signed-out users cannot. |
| Snapshot expiration | Image is removed while the event remains with an expired state. |
| CSV export | Active filters are preserved and spreadsheet formulas are escaped. |
| Single readable frame | Manual review; no automatic access command. |
| Distinct-frame agreement | Two matching readings belong to the same tracked vehicle; selected evidence matches published confidence and time. |
| Ambiguous vote | Tied plates cannot authorize access. |
| Directional segment | Entry crossing produces one event; reverse direction and crossing the line extension outside the segment do not. |
| New failure after success | Newest failed passage requires review; earlier authorization is labeled as historical. |
| Runtime blocked | Heartbeat can be online while GPU/model/camera readiness says blocked. |
| Polling independence | Slow secondary data does not delay the 500 ms current passage; partial failure can retry. |
| Hidden/logout races | Hidden pages abort reads; old responses cannot repopulate a cleared session. |
| Container restart | Sessions, records, snapshots and acknowledged commands persist; schema migration completes before API startup. |
| Both GPU engines | Same Windows process executes Torch and Paddle GPU operations; no CPU fallback. |
| Real-footage tracking | Record occlusions, identity switches, missed/duplicate crossings, false authorization and full-denominator latency. |

The acceptance owner signs the recorded results. Any failed row receives an
issue ID, owner, corrective action, and retest date. Real-model scenarios remain
blocked until trained weights and the frozen validation threshold are available.
