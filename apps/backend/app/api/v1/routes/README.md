# API routes

- `access_log.py`: the access log, one passage, and a day's statistics
- `accounts.py`: dashboard sign-in, sign-out and the current account
- `passages.py`: the worker's passage protocol (start, snapshot, confirmed plate or recognition failure)
- `runtime.py`: monitor, recognition failures, marking a passage displayed, heartbeats, snapshots and gate commands
- `whitelist.py`: listing and changing whitelist entries

Routes validate authentication and wire data. The passage workflow and access
decision live in `app.services`.
