# Targets

## Command descriptions

| Command | What it does |
|---|---|
| `hawkbit targets list` | Retrieves targets from hawkBit, with optional pagination. |
| `hawkbit targets get <target-id>` | Retrieves full details of one target. |
| `hawkbit targets create <controller-id>` | Creates a target and returns its security token. |
| `hawkbit targets delete-inactive` | Deletes targets inactive for a duration (`--months`, `--days`, `--hours`). |

## `targets list`

Purpose: view all known targets and their high-level status.

The output includes an `inactive` column when available (derived from target poll overdue state).

```bash
hawkbit targets list -o table
```

With pagination:

```bash
hawkbit targets list --limit 100 --offset 0 -o table
```

## `targets get`

Purpose: inspect a single target in detail (metadata and state).

```bash
hawkbit targets get <target-id> -o table
```

## `targets create`

Purpose: register a device before its first contact. With target token
authentication, hawkBit only accepts a device whose target exists; the
returned `securityToken` goes into the device configuration.

```bash
hawkbit targets create dev-1 -o table
```

Get only the token, for a provisioning script:

```bash
TOKEN=$(hawkbit targets create dev-1 | jq -r .securityToken)
```

hawkBit generates the security token unless one is given:

```bash
hawkbit targets create dev-1 --name "Device 1" --description "lab bench" --security-token <token>
```

Other options:

- `--group`: target group, hierarchical with `/` (example: `europe/site-a`).
- `--target-type`: target type id; hawkBit then only assigns distribution sets
  of the types compatible with it.

## `targets delete-inactive`

Purpose: remove stale targets based on `lastControllerRequestAt`.

Dry-run preview:

```bash
hawkbit targets delete-inactive --days 30 --dry-run -o table
```

Execute deletion:

```bash
hawkbit targets delete-inactive --days 30 --execute -o table
```

Delete all targets currently marked inactive:

```bash
hawkbit targets delete-inactive --by-inactive-flag --execute -o table
```

Notes:

- Inactivity threshold accepts months/days/hours (months are treated as 30 days).
- Use `--exclude-never-seen` to avoid deleting targets with no `lastControllerRequestAt`.
- `--by-inactive-flag` ignores duration options and uses each target `inactive` state.
