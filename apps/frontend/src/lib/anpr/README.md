# Frontend ALPR boundary

The dashboard is a thin client. FastAPI owns access decisions and MySQL stores
passages and the whitelist.

| File          | Responsibility                                                               |
| ------------- | ---------------------------------------------------------------------------- |
| `types.ts`    | Browser-facing types for the API response shapes.                            |
| `api.ts`      | Every HTTP call and every `snake_case` to `camelCase` conversion.            |
| `store.tsx`   | Session and current view state, refreshed through REST polling.              |
| `evaluate.ts` | Plate text normalization for form UX only; no validation or access decision. |

Dashboard components must display the backend `access_decision` and `reason`.
They must not import a local decision evaluator or persist passages or whitelist
entries in browser storage. `localStorage` is reserved for harmless UI
preferences such as the theme.

Authentication uses the server's opaque HttpOnly session cookie. The browser
cannot read device API keys; worker and controller credentials belong only to
their Python processes.
