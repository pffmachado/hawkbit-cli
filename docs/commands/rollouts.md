# Rollouts

## Command descriptions

| Command | What it does |
|---|---|
| `hawkbit rollouts list` | Retrieves rollout entities and their status. |
| `hawkbit rollouts create` | Creates a rollout using distribution set + target filter query. |

## `rollouts list`

Purpose: monitor rollout progress and state.

```bash
hawkbit rollouts list -o table
```

## `rollouts create`

Purpose: create a new rollout.

```bash
hawkbit rollouts create \
  --name rollout-a \
  --distribution-set-id 33 \
  --target-filter-query 'name==prod-*' \
  --type forced \
  --amount-groups 3 \
  -o table
```
