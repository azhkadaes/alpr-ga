# API routes

- `accounts.py`: dashboard sign-in, sign-out and the current account
- `passages.py`: the worker's passage protocol (start, snapshot, confirmed plate or recognition failure)
- `records.py`: whitelist, access log and daily statistics
- `runtime.py`: monitor, recognition failures, marking a passage displayed, heartbeats, snapshots and gate commands

Routes validate authentication and wire data. The passage workflow and access
decision live in `app.services`.
