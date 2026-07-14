# Targets

## Command descriptions

| Command | What it does |
|---|---|
| `hawkbit targets list` | Retrieves targets from hawkBit, with optional pagination. |
| `hawkbit targets get <target-id>` | Retrieves full details of one target. |

## `targets list`

Purpose: view all known targets and their high-level status.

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
