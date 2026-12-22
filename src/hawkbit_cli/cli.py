from __future__ import annotations

import json
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import httpx
import typer
from rich.console import Console
from rich.table import Table

from hawkbit_cli.management import HawkbitManagementClient
from hawkbit_cli.utils import (
    HawkbitCliError,
    config_file_path,
    get_profile,
    load_config,
    mask_secret,
    merge_not_none,
    save_config,
)

HELP_CONTEXT = {"help_option_names": ["--help"]}
ARTIFACT_OPTION = typer.Option(
    ...,
    exists=True,
    file_okay=True,
    dir_okay=False,
    readable=True,
)
OPTIONAL_ARTIFACT_OPTION = typer.Option(
    None,
    exists=True,
    file_okay=True,
    dir_okay=False,
    readable=True,
)
OPTIONAL_MODULE_IDS_OPTION = typer.Option(
    None,
    "--module-id",
    help="Existing software module id to add to the distribution set (repeatable).",
)
MODULE_IDS_OPTION = typer.Option(
    ...,
    "--module-id",
    help="Software module id to add to the distribution set (repeatable).",
)

app = typer.Typer(
    help="hawkBit CLI client for Management API.",
    context_settings=HELP_CONTEXT,
    no_args_is_help=True,
    invoke_without_command=True,
)
config_app = typer.Typer(
    help="Manage local CLI profiles.",
    context_settings=HELP_CONTEXT,
    no_args_is_help=True,
    invoke_without_command=True,
)
targets_app = typer.Typer(
    help="Target operations.",
    context_settings=HELP_CONTEXT,
    no_args_is_help=True,
    invoke_without_command=True,
)
distributions_app = typer.Typer(
    help="Distribution set operations.",
    context_settings=HELP_CONTEXT,
    no_args_is_help=True,
    invoke_without_command=True,
)
modules_app = typer.Typer(
    help="Software module operations.",
    context_settings=HELP_CONTEXT,
    no_args_is_help=True,
    invoke_without_command=True,
)
rollouts_app = typer.Typer(
    help="Rollout operations.",
    context_settings=HELP_CONTEXT,
    no_args_is_help=True,
    invoke_without_command=True,
)
deployment_app = typer.Typer(
    help="Deployment operations.",
    context_settings=HELP_CONTEXT,
    no_args_is_help=True,
    invoke_without_command=True,
)
target_filters_app = typer.Typer(
    help="Target filter operations.",
    context_settings=HELP_CONTEXT,
    no_args_is_help=True,
    invoke_without_command=True,
)

app.add_typer(config_app, name="config")
app.add_typer(targets_app, name="targets")
app.add_typer(distributions_app, name="distributions")
app.add_typer(modules_app, name="modules")
app.add_typer(rollouts_app, name="rollouts")
app.add_typer(deployment_app, name="deployment")
app.add_typer(target_filters_app, name="target-filters")


def _echo_json(payload: dict[str, Any] | list[dict[str, Any]]) -> None:
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))


def _echo_list(
    items: list[dict[str, Any]],
    output: Literal["json", "table"],
    preferred_columns: Sequence[str],
) -> None:
    if output == "json":
        _echo_json(items)
        return

    columns = [name for name in preferred_columns if any(name in row for row in items)]
    if not columns and items:
        columns = list(items[0].keys())[:6]
    if not columns:
        typer.echo("No data.")
        return

    table = Table(show_header=True, header_style="bold cyan")
    for col in columns:
        table.add_column(col)
    for row in items:
        table.add_row(*[str(row.get(col, "")) for col in columns])
    Console().print(table)


def _echo_object(payload: dict[str, Any], output: Literal["json", "table"]) -> None:
    if output == "json":
        _echo_json(payload)
        return
    if not payload:
        typer.echo("No data.")
        return

    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("field")
    table.add_column("value")
    for key, value in payload.items():
        if isinstance(value, (dict, list)):
            display = json.dumps(value, sort_keys=True)
        else:
            display = str(value)
        table.add_row(str(key), display)
    Console().print(table)


def _parse_timestamp(value: Any) -> datetime | None:
    if isinstance(value, (int, float)):
        seconds = float(value) / 1000.0 if value > 1_000_000_000_000 else float(value)
        try:
            return datetime.fromtimestamp(seconds, tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str):
        candidate = value.strip()
        if not candidate:
            return None
        try:
            return datetime.fromisoformat(candidate.replace("Z", "+00:00")).astimezone(UTC)
        except ValueError:
            return None
    return None


def _target_inactive_value(target: dict[str, Any]) -> bool | None:
    inactive = target.get("inactive")
    if isinstance(inactive, bool):
        return inactive
    poll_status = target.get("pollStatus")
    if isinstance(poll_status, dict):
        overdue = poll_status.get("overdue")
        if isinstance(overdue, bool):
            return overdue
    return None


def _effective_profile_name(profile_name: str | None) -> str | None:
    if profile_name:
        return profile_name
    config = load_config()
    profiles = config.get("profiles", {})
    active_profile = config.get("active_profile")
    if isinstance(active_profile, str) and active_profile in profiles:
        return active_profile
    if "default" in profiles:
        return "default"
    if len(profiles) == 1:
        return next(iter(profiles.keys()))
    return None


def _resolve_required(profile_name: str | None, key: str, cli_value: str | None = None) -> str:
    if cli_value:
        return cli_value
    env_map = {
        "management_url": "HAWKBIT_MANAGEMENT_URL",
        "username": "HAWKBIT_USERNAME",
        "password": "HAWKBIT_PASSWORD",
    }
    env_key = env_map.get(key)
    if env_key and os.getenv(env_key):
        return os.environ[env_key]
    effective_profile = _effective_profile_name(profile_name)
    if effective_profile:
        profile = get_profile(effective_profile)
        value = profile.get(key)
        if value:
            return value
        raise HawkbitCliError(
            f"Missing '{key}' for profile '{effective_profile}'. "
            f"Use 'hawkbit config set --profile {effective_profile} --{key.replace('_', '-')} ...'"
        )
    raise HawkbitCliError(
        f"Missing '{key}'. Provide '--{key.replace('_', '-')}', "
        f"set env '{env_key}', or use '--profile'."
    )


def _resolve_optional(
    profile_name: str | None,
    key: str,
    cli_value: str | None = None,
) -> str | None:
    if cli_value:
        return cli_value
    env_map = {
        "oidc_token": "HAWKBIT_OIDC_TOKEN",
    }
    env_key = env_map.get(key)
    if env_key and os.getenv(env_key):
        return os.environ[env_key]
    effective_profile = _effective_profile_name(profile_name)
    if not effective_profile:
        return None
    profile = get_profile(effective_profile)
    value = profile.get(key)
    if isinstance(value, str) and value:
        return value
    return None


def _resolve_verify_ssl(profile_name: str | None, cli_value: bool | None = None) -> bool:
    if cli_value is not None:
        return cli_value
    env_value = os.getenv("HAWKBIT_VERIFY_SSL")
    if env_value is not None:
        return env_value.lower() not in {"0", "false", "no", "off"}
    effective_profile = _effective_profile_name(profile_name)
    if not effective_profile:
        return True
    profile = get_profile(effective_profile)
    value = profile.get("verify_ssl")
    if value is None:
        return True
    if isinstance(value, bool):
        return value
    raise HawkbitCliError(f"Invalid verify_ssl value in profile '{effective_profile}': {value!r}")


def _build_client(
    profile_name: str | None,
    management_url: str | None,
    username: str | None,
    password: str | None,
    verify_ssl: bool | None,
    oidc_token: str | None,
) -> HawkbitManagementClient:
    base_url = _resolve_required(profile_name, "management_url", management_url)
    resolved_token = _resolve_optional(profile_name, "oidc_token", oidc_token)
    resolved_verify_ssl = _resolve_verify_ssl(profile_name, verify_ssl)
    if resolved_token:
        return HawkbitManagementClient(
            base_url=base_url,
            oidc_token=resolved_token,
            verify_ssl=resolved_verify_ssl,
        )
    return HawkbitManagementClient(
        base_url=base_url,
        username=_resolve_required(profile_name, "username", username),
        password=_resolve_required(profile_name, "password", password),
        verify_ssl=resolved_verify_ssl,
    )


@app.callback(invoke_without_command=True)
def root(ctx: typer.Context) -> None:
    """hawkBit CLI."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
        raise typer.Exit(0)


def _show_group_help(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
        raise typer.Exit(0)


@config_app.callback(invoke_without_command=True)
def config_root(ctx: typer.Context) -> None:
    _show_group_help(ctx)


@targets_app.callback(invoke_without_command=True)
def targets_root(ctx: typer.Context) -> None:
    _show_group_help(ctx)


@distributions_app.callback(invoke_without_command=True)
def distributions_root(ctx: typer.Context) -> None:
    _show_group_help(ctx)


@modules_app.callback(invoke_without_command=True)
def modules_root(ctx: typer.Context) -> None:
    _show_group_help(ctx)


@rollouts_app.callback(invoke_without_command=True)
def rollouts_root(ctx: typer.Context) -> None:
    _show_group_help(ctx)


@deployment_app.callback(invoke_without_command=True)
def deployment_root(ctx: typer.Context) -> None:
    _show_group_help(ctx)


@target_filters_app.callback(invoke_without_command=True)
def target_filters_root(ctx: typer.Context) -> None:
    _show_group_help(ctx)


def _run_distribution_create_full_flow(
    client: HawkbitManagementClient,
    *,
    module_name: str,
    version: str,
    artifact: Path,
    module_type: str,
    distribution_type: str,
    vendor: str,
    description: str,
    upload_filename: str | None,
    required_migration_step: bool,
    extra_module_ids: Sequence[int] = (),
) -> dict[str, Any]:
    module = client.create_software_module(
        name=module_name,
        version=version,
        module_type=module_type,
        description=description,
        vendor=vendor,
    )
    module_id = module.get("id")
    if not isinstance(module_id, int):
        raise HawkbitCliError("Failed to create software module: missing module id in response.")

    artifact_info = client.upload_software_module_artifact(
        software_module_id=module_id,
        artifact_path=artifact,
        filename=upload_filename,
    )

    distribution = client.create_distribution_set(
        name=module_name,
        version=version,
        distribution_type=distribution_type,
        description=description,
        required_migration_step=required_migration_step,
    )
    distribution_id = distribution.get("id")
    if not isinstance(distribution_id, int):
        raise HawkbitCliError(
            "Failed to create distribution set: missing distribution id in response."
        )

    module_ids = [module_id, *extra_module_ids]
    client.assign_software_modules_to_distribution_set(distribution_id, module_ids)
    distribution_after = client.get_distribution_set(distribution_id)
    return {
        "softwareModuleId": module_id,
        "softwareModuleName": module.get("name", module_name),
        "softwareModuleVendor": module.get("vendor", vendor),
        "artifactId": artifact_info.get("id"),
        "artifactFilename": artifact_info.get("providedFilename", artifact.name),
        "distributionSetId": distribution_id,
        "distributionSetName": distribution_after.get("name", module_name),
        "distributionSetVersion": distribution_after.get("version", version),
        "distributionSetComplete": distribution_after.get("complete"),
        "softwareModuleIds": module_ids,
    }


def _assign_modules_summary(
    client: HawkbitManagementClient,
    distribution_id: int,
    module_ids: Sequence[int],
) -> dict[str, Any]:
    client.assign_software_modules_to_distribution_set(distribution_id, list(module_ids))
    distribution_after = client.get_distribution_set(distribution_id)
    return {
        "distributionSetId": distribution_id,
        "distributionSetName": distribution_after.get("name"),
        "distributionSetVersion": distribution_after.get("version"),
        "distributionSetComplete": distribution_after.get("complete"),
        "softwareModuleIds": list(module_ids),
    }


@config_app.command("set")
def config_set(
    profile: str = typer.Option("default"),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
) -> None:
    """Create or update a local profile with management API credentials."""
    config = load_config()
    profiles = config.setdefault("profiles", {})
    existing = profiles.get(profile, {})
    profiles[profile] = merge_not_none(
        existing,
        {
            "management_url": management_url,
            "username": username,
            "password": password,
            "oidc_token": oidc_token,
            "verify_ssl": verify_ssl,
        },
    )
    if "active_profile" not in config and profile in profiles:
        config["active_profile"] = profile
    save_config(config)
    typer.echo(f"Profile '{profile}' saved.")


@config_app.command("show")
def config_show(
    profile: str | None = typer.Option(None),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Show profile configuration values (password masked)."""
    effective_profile = _effective_profile_name(profile)
    if not effective_profile:
        raise HawkbitCliError("No profile available. Create one with 'hawkbit config set ...'.")
    data = get_profile(effective_profile)
    payload = dict(data)
    payload["profile"] = effective_profile
    payload["password"] = mask_secret(payload.get("password"))
    payload["oidc_token"] = mask_secret(payload.get("oidc_token"))
    _echo_object(payload, output)


@config_app.command("path")
def config_path(
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Print the path of the local hawkbit-cli configuration file."""
    _echo_object({"path": str(config_file_path())}, output)


@config_app.command("use")
def config_use(profile: str) -> None:
    """Set the active profile used by commands when --profile is omitted."""
    config = load_config()
    profiles = config.get("profiles", {})
    if profile not in profiles:
        raise HawkbitCliError(f"Profile '{profile}' does not exist.")
    config["active_profile"] = profile
    save_config(config)
    typer.echo(f"Active profile set to '{profile}'.")


@config_app.command("current")
def config_current(
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Show the currently active profile name."""
    current = _effective_profile_name(None)
    if not current:
        raise HawkbitCliError("No profile available. Create one with 'hawkbit config set ...'.")
    _echo_object({"active_profile": current}, output)


@config_app.command("list")
def config_list(
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """List all configured profiles and identify the active one."""
    config = load_config()
    profiles = config.get("profiles", {})
    active = _effective_profile_name(None)
    rows = [{"profile": name, "active": name == active} for name in sorted(profiles.keys())]
    _echo_list(rows, output, ("profile", "active"))


@targets_app.command("list")
def targets_list(
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
    limit: int = typer.Option(50, min=1),
    offset: int = typer.Option(0, min=0),
) -> None:
    """List targets from the hawkBit Management API."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        targets = client.list_targets(limit=limit, offset=offset)
        enriched_targets = [
            {**target, "inactive": _target_inactive_value(target)} for target in targets
        ]
        _echo_list(
            enriched_targets,
            output,
            (
                "controllerId",
                "name",
                "updateStatus",
                "inactive",
                "lastControllerRequestAt",
                "address",
            ),
        )
    finally:
        client.close()


@targets_app.command("get")
def targets_get(
    target_id: str,
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Get detailed information for a single target."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_object(client.get_target(target_id), output)
    finally:
        client.close()


@targets_app.command("create")
def targets_create(
    controller_id: str,
    name: str | None = typer.Option(None, help="Display name (defaults to the controller id)."),
    description: str | None = typer.Option(None, help="Free text description."),
    security_token: str | None = typer.Option(
        None,
        hide_input=True,
        help="Target security token (generated by hawkBit when omitted).",
    ),
    group: str | None = typer.Option(
        None, help="Target group, hierarchical with '/' (example: europe/site-a)."
    ),
    target_type_id: int | None = typer.Option(
        None,
        "--target-type",
        help="Target type id, restricting the distribution set types assignable to it.",
    ),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Create a target; the output includes its security token for the device."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_object(
            client.create_target(
                controller_id=controller_id,
                name=name,
                description=description,
                security_token=security_token,
                group=group,
                target_type_id=target_type_id,
            ),
            output,
        )
    finally:
        client.close()


@targets_app.command("delete-inactive")
def targets_delete_inactive(
    months: int = typer.Option(0, min=0),
    days: int = typer.Option(0, min=0),
    hours: int = typer.Option(0, min=0),
    by_inactive_flag: bool = typer.Option(
        False,
        "--by-inactive-flag/--by-last-seen",
        help="Match targets by inactive flag instead of last seen timestamp.",
    ),
    include_never_seen: bool = typer.Option(
        True,
        "--include-never-seen/--exclude-never-seen",
        help="Also delete targets without lastControllerRequestAt.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run/--execute",
        help="Preview matched targets without deleting them.",
    ),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
    page_size: int = typer.Option(200, min=1),
) -> None:
    """Delete targets inactive for at least the given duration."""
    total_hours = hours + (days * 24) + (months * 30 * 24)
    if not by_inactive_flag and total_hours <= 0:
        raise HawkbitCliError(
            "Provide at least one positive duration: --months, --days, or --hours."
        )

    now = datetime.now(UTC)
    cutoff = None if by_inactive_flag else now - timedelta(hours=total_hours)

    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        offset = 0
        scanned = 0
        candidates: list[dict[str, Any]] = []
        deleted_ids: list[str] = []

        while True:
            page = client.list_targets(limit=page_size, offset=offset)
            if not page:
                break
            scanned += len(page)
            for target in page:
                target_id = target.get("controllerId")
                if not isinstance(target_id, str) or not target_id:
                    continue
                if by_inactive_flag:
                    if _target_inactive_value(target) is True:
                        candidates.append(
                            {
                                "controllerId": target_id,
                                "name": target.get("name"),
                                "lastControllerRequestAt": target.get("lastControllerRequestAt"),
                                "inactiveSinceHours": None,
                                "inactive": True,
                            }
                        )
                    continue
                last_seen = _parse_timestamp(target.get("lastControllerRequestAt"))
                if last_seen is None:
                    if include_never_seen:
                        candidates.append(
                            {
                                "controllerId": target_id,
                                "name": target.get("name"),
                                "lastControllerRequestAt": target.get("lastControllerRequestAt"),
                                "inactiveSinceHours": None,
                            }
                        )
                    continue

                if last_seen <= cutoff:
                    inactive_hours = int((now - last_seen).total_seconds() // 3600)
                    candidates.append(
                        {
                            "controllerId": target_id,
                            "name": target.get("name"),
                            "lastControllerRequestAt": target.get("lastControllerRequestAt"),
                            "inactiveSinceHours": inactive_hours,
                            "inactive": _target_inactive_value(target),
                        }
                    )
            if len(page) < page_size:
                break
            offset += page_size

        if not dry_run:
            for candidate in candidates:
                target_id = candidate["controllerId"]
                client.delete_target(target_id)
                deleted_ids.append(target_id)

        payload = {
            "months": months,
            "days": days,
            "hours": hours,
            "selectionMode": "inactiveFlag" if by_inactive_flag else "lastSeen",
            "cutoff": cutoff.isoformat() if cutoff is not None else None,
            "dryRun": dry_run,
            "includeNeverSeen": include_never_seen,
            "scanned": scanned,
            "matched": len(candidates),
            "deleted": len(deleted_ids),
            "deletedIds": deleted_ids,
            "targets": candidates,
        }
        _echo_object(payload, output)
    finally:
        client.close()


@target_filters_app.command("list")
def target_filters_list(
    q: str | None = typer.Option(
        None,
        help="Optional FIQL filter query.",
    ),
    sort: str | None = typer.Option(
        None,
        help="Optional sort expression (example: id:DESC).",
    ),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
    limit: int = typer.Option(50, min=1),
    offset: int = typer.Option(0, min=0),
) -> None:
    """List target filters."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_list(
            client.list_target_filters(limit=limit, offset=offset, q=q, sort=sort),
            output,
            (
                "id",
                "name",
                "query",
                "autoAssignDistributionSet",
                "autoAssignActionType",
                "autoAssignWeight",
            ),
        )
    finally:
        client.close()


@target_filters_app.command("get")
def target_filters_get(
    filter_id: int,
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Get a target filter by id."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_object(client.get_target_filter(filter_id), output)
    finally:
        client.close()


@target_filters_app.command("create")
def target_filters_create(
    name: str = typer.Option(...),
    query: str = typer.Option(...),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Create a target filter."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_object(
            client.create_target_filter(name=name, query=query),
            output,
        )
    finally:
        client.close()


@target_filters_app.command("delete")
def target_filters_delete(
    filter_id: int,
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Delete a target filter by id."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        result = client.delete_target_filter(filter_id)
        payload = {"targetFilterId": filter_id, "deleted": True}
        payload.update(result)
        _echo_object(payload, output)
    finally:
        client.close()


@distributions_app.command("list")
def distributions_list(
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
    limit: int = typer.Option(50, min=1),
    offset: int = typer.Option(0, min=0),
    query: str | None = typer.Option(
        None,
        "--query",
        "-q",
        help="FIQL filter, e.g. 'name==my-dist;version==1.*'.",
    ),
) -> None:
    """List distribution sets."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_list(
            client.list_distributions(limit=limit, offset=offset, q=query),
            output,
            ("id", "name", "version", "description", "createdBy", "lastModifiedAt"),
        )
    finally:
        client.close()


@distributions_app.command("create")
def distributions_create(
    name: str | None = typer.Option(
        None,
        help="Distribution name (required for distribution-only).",
    ),
    version: str = typer.Option(
        ...,
        help="Distribution version (and module version for full flow).",
    ),
    artifact: Path | None = OPTIONAL_ARTIFACT_OPTION,
    module_name: str | None = typer.Option(None),
    module_type: str = typer.Option("os"),
    distribution_type: str = typer.Option("os"),
    vendor: str = typer.Option("hawkbit-cli"),
    description: str = typer.Option("Created by hawkbit-cli create flow"),
    upload_filename: str | None = typer.Option(None),
    required_migration_step: bool = typer.Option(False),
    module_id: list[int] | None = OPTIONAL_MODULE_IDS_OPTION,
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Create a distribution set, or run full module+artifact+distribution flow.

    Use '--module-id' (repeatable) to add existing software modules, e.g. to build
    a set with an OS module and several application modules.
    """
    module_ids = module_id or []
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        if artifact is None and name is None:
            raise HawkbitCliError("'--name' is required for distribution-only creation.")
        if artifact is None and module_name is not None:
            raise HawkbitCliError(
                "'--module-name' requires '--artifact'. For distribution-only creation, "
                "use only '--name' and '--version'."
            )
        if artifact is not None and module_name is None:
            raise HawkbitCliError(
                "'--artifact' requires '--module-name'. For distribution-only creation, "
                "use only '--name' and '--version'."
            )

        if artifact is not None and module_name is not None:
            _echo_object(
                _run_distribution_create_full_flow(
                    client,
                    module_name=module_name,
                    version=version,
                    artifact=artifact,
                    module_type=module_type,
                    distribution_type=distribution_type,
                    vendor=vendor,
                    description=description,
                    upload_filename=upload_filename,
                    required_migration_step=required_migration_step,
                    extra_module_ids=module_ids,
                ),
                output,
            )
            return

        distribution_after = client.create_distribution_set(
            name=name,
            version=version,
            distribution_type=distribution_type,
            description=description,
            required_migration_step=required_migration_step,
        )
        if module_ids:
            distribution_id = distribution_after.get("id")
            if not isinstance(distribution_id, int):
                raise HawkbitCliError(
                    "Failed to create distribution set: missing distribution id in response."
                )
            _echo_object(_assign_modules_summary(client, distribution_id, module_ids), output)
            return
        summary = {
            "distributionSetId": distribution_after.get("id"),
            "distributionSetName": distribution_after.get("name", name),
            "distributionSetVersion": distribution_after.get("version", version),
            "distributionSetComplete": distribution_after.get("complete"),
        }
        _echo_object(summary, output)
    finally:
        client.close()


@distributions_app.command("add-modules")
def distributions_add_modules(
    distribution_id: int,
    module_id: list[int] = MODULE_IDS_OPTION,
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Add existing software modules to a distribution set."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_object(_assign_modules_summary(client, distribution_id, module_id), output)
    finally:
        client.close()


@distributions_app.command("delete")
def distributions_delete(
    distribution_id: int,
    delete_modules: bool = typer.Option(
        False,
        "--delete-modules/--keep-modules",
        help="Also delete software modules currently associated to this distribution.",
    ),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Delete a distribution set by id."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        associated_module_ids: list[int] = []
        if delete_modules:
            associated_modules = client.list_distribution_set_assigned_modules(distribution_id)
            associated_module_ids = sorted(
                {
                    module_id
                    for item in associated_modules
                    for module_id in [item.get("id")]
                    if isinstance(module_id, int)
                }
            )

        result = client.delete_distribution_set(distribution_id)
        deleted_module_ids: list[int] = []
        for module_id in associated_module_ids:
            client.delete_software_module(module_id)
            deleted_module_ids.append(module_id)

        payload = {"distributionSetId": distribution_id, "deleted": True}
        if delete_modules:
            payload["deletedSoftwareModuleIds"] = deleted_module_ids
        payload.update(result)
        _echo_object(payload, output)
    finally:
        client.close()


@modules_app.command("list")
def modules_list(
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
    limit: int = typer.Option(50, min=1),
    offset: int = typer.Option(0, min=0),
    query: str | None = typer.Option(
        None,
        "--query",
        "-q",
        help="FIQL filter, e.g. 'name==my-module;version==1.*'.",
    ),
) -> None:
    """List software modules."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_list(
            client.list_software_modules(limit=limit, offset=offset, q=query),
            output,
            ("id", "name", "version", "type", "vendor", "createdBy"),
        )
    finally:
        client.close()


@modules_app.command("create")
def modules_create(
    name: str = typer.Option(..., help="Software module name."),
    version: str = typer.Option(..., help="Software module version."),
    module_type: str = typer.Option("os", help="Software module type key."),
    vendor: str = typer.Option("hawkbit-cli"),
    description: str = typer.Option("Created by hawkbit-cli"),
    artifact: Path | None = OPTIONAL_ARTIFACT_OPTION,
    upload_filename: str | None = typer.Option(None),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Create a software module, optionally uploading an artifact to it."""
    if upload_filename is not None and artifact is None:
        raise HawkbitCliError("'--upload-filename' requires '--artifact'.")
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        module = client.create_software_module(
            name=name,
            version=version,
            module_type=module_type,
            description=description,
            vendor=vendor,
        )
        module_id = module.get("id")
        if not isinstance(module_id, int):
            raise HawkbitCliError(
                "Failed to create software module: missing module id in response."
            )
        payload: dict[str, Any] = {
            "softwareModuleId": module_id,
            "softwareModuleName": module.get("name", name),
            "softwareModuleVersion": module.get("version", version),
            "softwareModuleType": module.get("type", module_type),
        }
        if artifact is not None:
            artifact_info = client.upload_software_module_artifact(
                software_module_id=module_id,
                artifact_path=artifact,
                filename=upload_filename,
            )
            payload["artifactId"] = artifact_info.get("id")
            payload["artifactFilename"] = artifact_info.get("providedFilename", artifact.name)
        _echo_object(payload, output)
    finally:
        client.close()


@modules_app.command("delete")
def modules_delete(
    module_id: int,
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Delete a software module by id."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        result = client.delete_software_module(module_id)
        payload = {"softwareModuleId": module_id, "deleted": True}
        payload.update(result)
        _echo_object(payload, output)
    finally:
        client.close()


@rollouts_app.command("list")
def rollouts_list(
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
    limit: int = typer.Option(50, min=1),
    offset: int = typer.Option(0, min=0),
) -> None:
    """List rollouts."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_list(
            client.list_rollouts(limit=limit, offset=offset),
            output,
            ("id", "name", "status", "forced", "createdBy", "lastModifiedAt"),
        )
    finally:
        client.close()


@rollouts_app.command("create")
def rollouts_create(
    name: str = typer.Option(...),
    distribution_set_id: int = typer.Option(..., "--distribution-set-id"),
    target_filter_query: str = typer.Option(..., "--target-filter-query"),
    description: str | None = typer.Option(None),
    amount_groups: int | None = typer.Option(None, "--amount-groups", min=1),
    action_type: Literal["forced", "soft", "timeforced", "downloadonly"] | None = typer.Option(
        None,
        "--type",
    ),
    start_at: int | None = typer.Option(
        None,
        help="Epoch milliseconds to schedule rollout start.",
    ),
    forcetime: int | None = typer.Option(
        None,
        help="Epoch milliseconds used for timeforced action type.",
    ),
    dynamic: bool | None = typer.Option(
        None,
        "--dynamic/--no-dynamic",
    ),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Create a rollout."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        created = client.create_rollout(
            name=name,
            distribution_set_id=distribution_set_id,
            target_filter_query=target_filter_query,
            description=description,
            amount_groups=amount_groups,
            action_type=action_type,
            start_at=start_at,
            forcetime=forcetime,
            dynamic=dynamic,
        )
        _echo_object(created, output)
    finally:
        client.close()


@deployment_app.command("get")
def deployment_get(
    target_id: str,
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Show the distribution assignment for a target."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_object(client.get_target_assigned_distribution(target_id), output)
    finally:
        client.close()


@deployment_app.command("history")
def deployment_history(
    target_id: str,
    q: str | None = typer.Option(
        None,
        help="Optional FIQL filter (example: active==true).",
    ),
    sort: str = typer.Option(
        "id:DESC",
        help="Sort expression understood by hawkBit (example: id:DESC, createdAt:ASC).",
    ),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
    limit: int = typer.Option(50, min=1),
    offset: int = typer.Option(0, min=0),
) -> None:
    """Show action history for a target."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_list(
            client.list_target_actions(target_id, limit=limit, offset=offset, q=q, sort=sort),
            output,
            ("id", "type", "active", "status", "rolloutName", "weight", "lastModifiedAt"),
        )
    finally:
        client.close()


@deployment_app.command("progress")
def deployment_progress(
    target_id: str,
    action_id: int,
    sort: str = typer.Option(
        "id:DESC",
        help="Sort expression understood by hawkBit (example: id:DESC, createdAt:ASC).",
    ),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
    limit: int = typer.Option(50, min=1),
    offset: int = typer.Option(0, min=0),
) -> None:
    """Show status/progress entries for one target action."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        action = client.get_target_action(target_id, action_id)
        status = client.list_target_action_status(
            target_id=target_id,
            action_id=action_id,
            limit=limit,
            offset=offset,
            sort=sort,
        )
        payload = {
            "targetId": target_id,
            "actionId": action_id,
            "action": action,
            "progress": status,
        }
        _echo_object(payload, output)
    finally:
        client.close()


@deployment_app.command("assign")
def deployment_assign(
    target_id: str,
    distribution_id: int | None = typer.Argument(None),
    action_type: Literal["forced", "soft", "timeforced", "downloadonly"] = typer.Option(
        "forced",
        "--type",
    ),
    weight: int | None = typer.Option(None),
    offline: bool = typer.Option(False, "--offline/--no-offline"),
    artifact: Path | None = OPTIONAL_ARTIFACT_OPTION,
    module_name: str | None = typer.Option(None),
    version: str | None = typer.Option(None),
    module_type: str = typer.Option("os"),
    distribution_type: str = typer.Option("os"),
    vendor: str = typer.Option("hawkbit-cli"),
    description: str = typer.Option("Created by hawkbit-cli deployment assign flow"),
    upload_filename: str | None = typer.Option(None),
    required_migration_step: bool = typer.Option(False),
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Assign a distribution set to a target (optionally with create-and-assign full flow)."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        full_flow_requested = any(value is not None for value in (artifact, module_name, version))
        created_summary: dict[str, Any] | None = None
        final_distribution_id = distribution_id

        if full_flow_requested:
            if distribution_id is not None:
                raise HawkbitCliError(
                    "Do not pass '<distribution-id>' when using full flow options."
                )
            if artifact is None or module_name is None or version is None:
                raise HawkbitCliError(
                    "Full flow requires '--artifact', '--module-name', and '--version'."
                )
            created_summary = _run_distribution_create_full_flow(
                client,
                module_name=module_name,
                version=version,
                artifact=artifact,
                module_type=module_type,
                distribution_type=distribution_type,
                vendor=vendor,
                description=description,
                upload_filename=upload_filename,
                required_migration_step=required_migration_step,
            )
            created_distribution_id = created_summary.get("distributionSetId")
            if not isinstance(created_distribution_id, int):
                raise HawkbitCliError(
                    "Failed to resolve created distribution set id for deployment."
                )
            final_distribution_id = created_distribution_id

        if final_distribution_id is None:
            raise HawkbitCliError(
                "Missing '<distribution-id>'. Provide it directly or use full flow options."
            )

        assigned = client.assign_distribution_to_target(
            target_id=target_id,
            distribution_id=final_distribution_id,
            action_type=action_type,
            weight=weight,
            offline=offline,
        )
        payload = {
            "targetId": target_id,
            "distributionSetId": final_distribution_id,
            "assignmentType": action_type,
            "offline": offline,
            "assigned": assigned,
        }
        if created_summary is not None:
            payload["created"] = created_summary
        _echo_object(payload, output)
    finally:
        client.close()


@deployment_app.command("remove")
def deployment_remove(
    target_id: str,
    profile: str | None = typer.Option(None),
    management_url: str | None = typer.Option(None),
    username: str | None = typer.Option(None),
    password: str | None = typer.Option(None, hide_input=True),
    oidc_token: str | None = typer.Option(None, hide_input=True),
    verify_ssl: bool | None = typer.Option(None, "--verify-ssl/--no-verify-ssl"),
    output: Literal["json", "table"] = typer.Option("json", "--output", "-o"),
) -> None:
    """Remove a target's current distribution assignment."""
    client = _build_client(profile, management_url, username, password, verify_ssl, oidc_token)
    try:
        _echo_object(client.remove_target_assignment(target_id), output)
    finally:
        client.close()


def _main() -> int:
    try:
        app()
    except HawkbitCliError as error:
        typer.echo(f"Error: {error}", err=True)
        return 2
    except httpx.HTTPStatusError as error:
        typer.echo(
            f"HTTP error {error.response.status_code} for {error.request.method} "
            f"{error.request.url}",
            err=True,
        )
        return 1
    except httpx.HTTPError as error:
        typer.echo(f"Network error: {error}", err=True)
        return 1
    return 0


def main() -> None:
    if len(sys.argv) == 1:
        sys.argv.append("--help")
    elif len(sys.argv) == 2 and sys.argv[1] in {
        "config",
        "targets",
        "target-filters",
        "distributions",
        "modules",
        "rollouts",
        "deployment",
    }:
        sys.argv.append("--help")
    raise SystemExit(_main())


if __name__ == "__main__":
    main()
