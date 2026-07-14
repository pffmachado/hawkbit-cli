# Commands overview

Use `--help` at any level:

```bash
hawkbit --help
hawkbit targets --help
hawkbit distributions --help
```

## Complete command reference

| Command | Description |
|---|---|
| `hawkbit config set` | Create or update a local profile with URL, credentials or OIDC token, and SSL verification settings. |
| `hawkbit config show` | Show profile configuration values (password is masked). |
| `hawkbit config path` | Show the config file location used by the CLI. |
| `hawkbit config use` | Set the active profile used when `--profile` is omitted. |
| `hawkbit config current` | Show the active profile. |
| `hawkbit config list` | List all profiles and indicate which one is active. |
| `hawkbit targets list` | List targets from hawkBit Management API. |
| `hawkbit targets get <target-id>` | Get details of a specific target. |
| `hawkbit distributions list` | List distribution sets. |
| `hawkbit distributions create` | Create distribution set only (`--name` + `--version`) or run full flow (`--module-name` + `--artifact` + `--version`). |
| `hawkbit distributions delete <distribution-id>` | Delete a distribution set by id, optionally deleting associated software modules with `--delete-modules`. |
| `hawkbit modules list` | List software modules. |
| `hawkbit modules delete <module-id>` | Delete a software module by id. |
| `hawkbit rollouts list` | List rollouts. |
| `hawkbit deployment get <target-id>` | Show assigned distribution for a target. |
| `hawkbit deployment assign <target-id> [distribution-id]` | Assign an existing distribution id, or run full flow with `--artifact --module-name --version` and then assign it. |
| `hawkbit deployment remove <target-id>` | Remove assigned distribution from a target. |

## Common behavior

- Output format: `--output json|table` (`-o table` is useful in terminals)
- Auth/context resolution order:
  1. command flags
  1. environment variables
  1. active/default profile
- OIDC authentication: `--oidc-token` or `HAWKBIT_OIDC_TOKEN`

See each group page for focused examples and flags.

Group pages:

- [Config](config.md)
- [Targets](targets.md)
- [Distributions](distributions.md)
- [Modules](modules.md)
- [Rollouts](rollouts.md)
- [Deployment](deployment.md)
