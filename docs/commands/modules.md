# Modules

## Command descriptions

| Command | What it does |
|---|---|
| `hawkbit modules list` | Retrieves software modules from hawkBit. |
| `hawkbit modules delete <module-id>` | Deletes a software module by id. |

## `modules list`

Purpose: inspect existing software modules and versions.

```bash
hawkbit modules list -o table
```

## `modules delete`

Purpose: remove an existing software module.

```bash
hawkbit modules delete <module-id> -o table
```
