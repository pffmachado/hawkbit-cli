# Deployment

## Command descriptions

| Command | What it does |
|---|---|
| `hawkbit deployment get <target-id>` | Shows which distribution is currently assigned to a target. |
| `hawkbit deployment assign <target-id> [distribution-id]` | Assigns a distribution id to a target, or creates module+artifact+distribution first and then assigns it. |
| `hawkbit deployment remove <target-id>` | Removes current assignment from a target. |

## `deployment get`

Purpose: confirm what is currently deployed/assigned to a target.

```bash
hawkbit deployment get <target-id> -o table
```

## `deployment assign`

Purpose: initiate deployment by assigning a distribution set to a target.

```bash
hawkbit deployment assign <target-id> <distribution-id> \
  --type forced \
  -o table
```

Supported `--type` values:

- `forced`
- `soft`
- `timeforced`
- `downloadonly`

Optional flags:

- `--weight <int>`
- `--offline/--no-offline`

Full flow mode (create module + upload artifact + create distribution + assign):

```bash
hawkbit deployment assign <target-id> \
  --module-name my-firmware \
  --artifact ./firmware-update.fw \
  --version 1.0.0 \
  -o table
```

## `deployment remove`

Purpose: clear the target assignment when you need to stop/unset deployment.

```bash
hawkbit deployment remove <target-id> -o table
```
