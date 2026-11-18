# API contract matrix

`docs/API_CONTRACT.md` is the wire-format source of truth. Backend schemas validate snake_case payloads; `apps/frontend/src/lib/anpr/api.ts` alone maps them to camelCase.

| Contract area | Backend | Frontend | Compatibility rule |
| --- | --- | --- | --- |
| Successful inference | `EventInput`, `POST /inferences` | `WireEvent`, `WireLog` | Response remains exactly `event`, `log`, `gate_open` |
| Decisions | `evaluate_inference` | Display-only `Decision` types | Values and evaluation order are frozen |
| Errors | global handlers and `fail()` | `ApiError` | `{"error":{"code","message","field"}}` |
| Whitelist | strict Pydantic create/patch models | mapping functions in `api.ts` | Wire fields remain snake_case |
| Logs/statistics | MySQL query routes | List and filters use paginated `/logs`; opening a row fetches `/logs/{log_id}`; monitor reads `/stats/daily` | Detail is fetched on demand; wire fields remain snake_case |
| Whitelist listing | Paged `/whitelist`; aggregate `/whitelist/stats` | Store loads all pages; search, page counts, and status totals are computed in the UI | `/whitelist/stats` is available to other clients but not called by this UI |
| Authentication and roles | opaque server session cookie; Admin-only management dependencies | login provider; read-only whitelist and no demo controls for Security Officers | Additive `role` on account responses; management now requires Admin |
| Device events | hashed device credential | not callable from UI | Additive v1.1 interface |
| Observation provenance | raw OCR, normalized plate, model and thresholds | response remains display-focused | Stored fields are additive; successful response is frozen |
| Canonical plate identity | `plate_key` removes spacing for lookup and uniqueness; raw/display values remain | display plate is unchanged | No automatic character substitution; collisions must be resolved before migration 0004 |
| Gate commands | controller credential | status display only | Access decision and controller execution are distinct |
| Snapshots | authenticated managed storage | authenticated image URL | Filesystem paths never cross the API boundary |
| Recognition proof | `RecognitionContext`, `ingest` | `CurrentPassage` maps proof summary | Two matching distinct captured frames, unique leading plate vote and selected-frame confidence/timestamp; no post-crossing readings; dashboard simulation bypass is server-only |
| Current passage | `GET /monitor/current`, `current_monitor` | `PassageStatus`, historical result labels | Failed/timed-out newest crossing stays separate from last complete result; historical context stays null |
| Runtime readiness | worker heartbeat `RuntimeState`, scoped `GET /worker/config` | `runtimeLabel` | Online heartbeat does not imply GPU/model/camera readiness |
| Dashboard refresh | independent cancellable REST lanes | `store.tsx`: current passage 500 ms visible, sections 5 s, whitelist 30 s | Hidden pages abort reads; stale and previous-session responses cannot update current state |
| Production same-origin API | FastAPI remains the authentication authority | `server.ts` proxies `/api/` to `API_PROXY_TARGET` | Session cookies and authenticated snapshots pass through; failed upstream returns structured 503 |

A contract change must update the document, backend schema/route, frontend wire type, and contract tests in the same change.
