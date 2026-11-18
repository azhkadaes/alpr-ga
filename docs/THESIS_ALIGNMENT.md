# Thesis alignment: Admin and Security Officer

Date: 2026-11-02. Requirement: thesis SRS SEC-1 and SYS.Monitor.Whitelist.
The user explicitly chose separate Admin and Security Officer permissions.

## Permission contract

| Operation | Admin | Security Officer |
| --- | --- | --- |
| Monitor decisions, failures and device health | Yes | Yes |
| View logs, snapshots, filtered exports | Yes | Yes |
| Read whitelist | Yes | Yes |
| Create, edit, delete, restore or toggle whitelist | Yes | No |
| List/create/update accounts | Yes | No |
| Provision devices, disable devices or rotate device keys | Yes | No |
| Run/reset dashboard demo data | Yes | No |
| Publish worker data or acknowledge controller commands | Device credential | Device credential |

Server dependencies enforce the rules even for direct HTTP requests. The
existing frontend omits mutation controls for Security Officers and shows their
account role. No new styling system or dependencies were introduced. Account
creation defaults to Security Officer. Authenticated role changes revoke all
sessions for the changed account. An administrator cannot disable or demote
their current account; updates lock accounts and refresh the actor to avoid
concurrent cross-demotion.

## Upgrade procedure

Do not run migration against an unidentified database. Stop the API and retain
the normal database backup before applying the explicit schema upgrade.

From the backend directory, using the existing Python environment:

```powershell
python -m alembic upgrade head
python -m app.cli set-role --username YOUR_EXISTING_ADMIN_USERNAME --role admin
```

The migration adds `users.role`, constrained to `admin` or `security_officer`.
It assigns existing accounts Security Officer, since the earlier migration
0006 removed old role assignments and they cannot be inferred safely. Replace
the example username with the intended existing administrator. Restart the API
and sign in again. This change does not migrate a live database automatically.

For a new database, `python -m app.cli bootstrap --username NAME` creates an
Admin. An explicit `--role security_officer` creates an officer instead.
`set-role` is an operator-controlled recovery/provisioning command, and refuses
to demote the last active administrator.

## Scope of validation

The new role tests exercise every restricted endpoint as a Security Officer
without a database. The existing API test now expects 403 for Officer mutation
attempts. An additional MySQL integration test covers account creation,
self-demotion protection, promotion and use of a changed role by an existing
session. Run the full suite with a dedicated MySQL database ending in `_test`
to execute database-dependent tests. No SQLite replacement is supported.

See the separate thesis gap review for remaining model, evaluation, evidence,
and manuscript work. Restoring roles does not qualify real ALPR accuracy.
