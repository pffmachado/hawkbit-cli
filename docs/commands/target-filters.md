# Target Filters

## Command descriptions

| Command | What it does |
|---|---|
| `hawkbit target-filters list` | Retrieves target filters from hawkBit, with optional FIQL and sorting. |
| `hawkbit target-filters get <filter-id>` | Retrieves full details of one target filter. |
| `hawkbit target-filters create` | Creates a target filter with `--name` and `--query`. |
| `hawkbit target-filters delete <filter-id>` | Deletes a target filter by id. |

## `target-filters list`

Purpose: inspect all saved target filters from Target Filters Management.

```bash
hawkbit target-filters list -o table
```

With query and sorting:

```bash
hawkbit target-filters list --q 'name==prod*' --sort 'id:DESC' -o table
```

## `target-filters get`

Purpose: inspect one specific filter.

```bash
hawkbit target-filters get <filter-id> -o table
```

## `target-filters create`

Purpose: create reusable filters used by rollouts/management workflows.

```bash
hawkbit target-filters create \
  --name prod-filter \
  --query 'name==prod-*' \
  -o table
```

## `target-filters delete`

Purpose: remove an existing target filter.

```bash
hawkbit target-filters delete <filter-id> -o table
```
