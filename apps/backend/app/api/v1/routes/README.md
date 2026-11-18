# API routes

- `accounts.py`: dashboard sessions, local users, and devices
- `records.py`: whitelist, access logs, CSV export, and daily statistics
- `runtime.py`: worker ingestion, failures, health, snapshots, and gate commands

Routes validate authentication and wire data. Decision and ingestion workflows
remain in `app.services`.
