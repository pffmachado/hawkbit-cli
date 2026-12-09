# Modules

## Command descriptions

| Command | What it does |
|---|---|
| `hawkbit modules list` | Retrieves software modules from hawkBit (optionally filtered with `--query`). |
| `hawkbit modules create` | Creates a software module and optionally uploads an artifact to it. |
| `hawkbit modules delete <module-id>` | Deletes a software module by id. |

## `modules list`

Purpose: inspect existing software modules and versions.

```bash
hawkbit modules list -o table
```

Filter with a FIQL query, e.g. find a module by name and version:

```bash
hawkbit modules list --query 'name==my-app;version==1.0.0' -o table
```

## `modules create`

Purpose: create a software module, optionally uploading an artifact, so it can
be combined with other modules in a distribution set.

```bash
hawkbit modules create \
  --name my-app \
  --version 1.0.0 \
  --module-type application \
  --artifact ./app.bin \
  -o table
```

Behavior:

- `--module-type` defaults to `os`
- Software module vendor defaults to `hawkbit-cli`
- `--upload-filename` overrides the artifact file name and requires `--artifact`

## `modules delete`

Purpose: remove an existing software module.

```bash
hawkbit modules delete <module-id> -o table
```
