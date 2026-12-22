import json
import sys
import tempfile
import time
from pathlib import Path

from typer.testing import CliRunner

from hawkbit_cli.cli import app, main

runner = CliRunner()


def test_help_option() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Usage:" in result.stdout


def test_main_appends_help_when_no_args(monkeypatch) -> None:
    monkeypatch.setattr("sys.argv", ["hawkbit"])

    def fake_main() -> int:
        assert sys.argv[-1] == "--help"
        return 0

    monkeypatch.setattr("hawkbit_cli.cli._main", fake_main)
    try:
        main()
    except SystemExit as exc:
        assert exc.code == 0


def test_main_appends_help_for_subcommand_without_nested_command(monkeypatch) -> None:
    monkeypatch.setattr("sys.argv", ["hawkbit", "targets"])

    def fake_main() -> int:
        assert sys.argv[-1] == "--help"
        return 0

    monkeypatch.setattr("hawkbit_cli.cli._main", fake_main)
    try:
        main()
    except SystemExit as exc:
        assert exc.code == 0


def test_config_set_and_show(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        home = Path(tmpdir)
        monkeypatch.setattr("hawkbit_cli.utils.CONFIG_DIR", home / ".config" / "hawkbit")
        monkeypatch.setattr(
            "hawkbit_cli.utils.CONFIG_FILE",
            home / ".config" / "hawkbit" / "config.json",
        )

        result = runner.invoke(
            app,
            [
                "config",
                "set",
                "--profile",
                "default",
                "--management-url",
                "https://mgmt.example.test",
                "--username",
                "admin",
                "--password",
                "admin",
            ],
        )
        assert result.exit_code == 0

        show = runner.invoke(app, ["config", "show", "--profile", "default"])
        assert show.exit_code == 0
        payload = json.loads(show.stdout)
        assert payload["management_url"] == "https://mgmt.example.test"
        assert payload["username"] == "admin"
        assert payload["password"] == "a***n"


def test_config_path(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        home = Path(tmpdir)
        expected = home / ".config" / "hawkbit" / "config.json"
        monkeypatch.setattr("hawkbit_cli.utils.CONFIG_FILE", expected)
        result = runner.invoke(app, ["config", "path"])
        assert result.exit_code == 0
        payload = json.loads(result.stdout)
        assert payload["path"] == str(expected)


def test_management_command_without_profile(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"
            assert verify_ssl is False

        def list_targets(self, limit: int = 50, offset: int = 0):
            assert limit == 1
            assert offset == 0
            return [{"controllerId": "device-01"}]

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "targets",
            "list",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
            "--no-verify-ssl",
            "--limit",
            "1",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload[0]["controllerId"] == "device-01"
    assert payload[0]["inactive"] is None


def test_management_table_output(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"
            assert verify_ssl is True

        def list_targets(self, limit: int = 50, offset: int = 0):
            return [
                {
                    "controllerId": "device-01",
                    "name": "Device 01",
                    "updateStatus": "registered",
                    "pollStatus": {"overdue": True},
                    "address": "http://10.0.0.1",
                }
            ]

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "targets",
            "list",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
            "--verify-ssl",
            "--output",
            "table",
        ],
    )
    assert result.exit_code == 0
    assert "controllerId" in result.stdout
    assert "inactive" in result.stdout
    assert "device-01" in result.stdout


def test_default_profile_is_used_implicitly(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        home = Path(tmpdir)
        monkeypatch.setattr("hawkbit_cli.utils.CONFIG_DIR", home / ".config" / "hawkbit")
        monkeypatch.setattr(
            "hawkbit_cli.utils.CONFIG_FILE",
            home / ".config" / "hawkbit" / "config.json",
        )

        class FakeManagementClient:
            def __init__(
                self,
                base_url: str,
                username: str,
                password: str,
                verify_ssl: bool = True,
                timeout: float = 20.0,
                client=None,
            ) -> None:
                assert base_url == "https://mgmt.default.test"
                assert username == "admin"
                assert password == "admin"
                assert verify_ssl is False

            def list_targets(self, limit: int = 50, offset: int = 0):
                return [{"controllerId": "default-profile-device"}]

            def close(self) -> None:
                return

        monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)

        set_result = runner.invoke(
            app,
            [
                "config",
                "set",
                "--management-url",
                "https://mgmt.default.test",
                "--username",
                "admin",
                "--password",
                "admin",
                "--no-verify-ssl",
            ],
        )
        assert set_result.exit_code == 0

        list_result = runner.invoke(app, ["targets", "list"])
        assert list_result.exit_code == 0
        payload = json.loads(list_result.stdout)
        assert payload[0]["controllerId"] == "default-profile-device"


def test_active_profile_is_used_implicitly(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        home = Path(tmpdir)
        monkeypatch.setattr("hawkbit_cli.utils.CONFIG_DIR", home / ".config" / "hawkbit")
        monkeypatch.setattr(
            "hawkbit_cli.utils.CONFIG_FILE",
            home / ".config" / "hawkbit" / "config.json",
        )

        class FakeManagementClient:
            def __init__(
                self,
                base_url: str,
                username: str,
                password: str,
                verify_ssl: bool = True,
                timeout: float = 20.0,
                client=None,
            ) -> None:
                assert base_url == "https://mgmt.profile-b.test"
                assert username == "adminb"
                assert password == "passb"

            def list_targets(self, limit: int = 50, offset: int = 0):
                return [{"controllerId": "device-profile-b"}]

            def close(self) -> None:
                return

        monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)

        result_a = runner.invoke(
            app,
            [
                "config",
                "set",
                "--profile",
                "profile-a",
                "--management-url",
                "https://mgmt.profile-a.test",
                "--username",
                "admina",
                "--password",
                "passa",
            ],
        )
        assert result_a.exit_code == 0

        result_b = runner.invoke(
            app,
            [
                "config",
                "set",
                "--profile",
                "profile-b",
                "--management-url",
                "https://mgmt.profile-b.test",
                "--username",
                "adminb",
                "--password",
                "passb",
            ],
        )
        assert result_b.exit_code == 0

        use_result = runner.invoke(app, ["config", "use", "profile-b"])
        assert use_result.exit_code == 0

        current_result = runner.invoke(app, ["config", "current"])
        assert current_result.exit_code == 0
        current_payload = json.loads(current_result.stdout)
        assert current_payload["active_profile"] == "profile-b"

        list_result = runner.invoke(app, ["targets", "list"])
        assert list_result.exit_code == 0
        payload = json.loads(list_result.stdout)
        assert payload[0]["controllerId"] == "device-profile-b"


def test_targets_get_table_output(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def get_target(self, target_id: str):
            assert target_id == "device-01"
            return {"controllerId": "device-01", "name": "Device 01"}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "targets",
            "get",
            "device-01",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
            "-o",
            "table",
        ],
    )
    assert result.exit_code == 0
    assert "controllerId" in result.stdout
    assert "device-01" in result.stdout


def test_targets_delete_inactive_dry_run(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def list_targets(self, limit: int = 50, offset: int = 0):
            assert limit == 200
            assert offset == 0
            return [
                {"controllerId": "old-1", "lastControllerRequestAt": 0},
                {
                    "controllerId": "new-1",
                    "lastControllerRequestAt": int(time.time() * 1000),
                },
            ]

        def delete_target(self, target_id: str):
            raise AssertionError(f"delete_target should not be called in dry-run: {target_id}")

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "targets",
            "delete-inactive",
            "--hours",
            "1",
            "--dry-run",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["dryRun"] is True
    assert payload["matched"] == 1
    assert payload["deleted"] == 0
    assert payload["targets"][0]["controllerId"] == "old-1"


def test_targets_delete_inactive_execute(monkeypatch) -> None:
    class FakeManagementClient:
        deleted: list[str] = []

        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def list_targets(self, limit: int = 50, offset: int = 0):
            if offset == 0:
                return [
                    {"controllerId": "never-seen", "lastControllerRequestAt": None},
                    {"controllerId": "old-1", "lastControllerRequestAt": 0},
                ]
            return []

        def delete_target(self, target_id: str):
            self.deleted.append(target_id)
            return {}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "targets",
            "delete-inactive",
            "--days",
            "1",
            "--exclude-never-seen",
            "--execute",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["matched"] == 1
    assert payload["deleted"] == 1
    assert payload["deletedIds"] == ["old-1"]


def test_targets_delete_inactive_by_inactive_flag(monkeypatch) -> None:
    class FakeManagementClient:
        deleted: list[str] = []

        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def list_targets(self, limit: int = 50, offset: int = 0):
            if offset == 0:
                return [
                    {"controllerId": "inactive-a", "pollStatus": {"overdue": True}},
                    {"controllerId": "active-a", "pollStatus": {"overdue": False}},
                    {"controllerId": "inactive-b", "inactive": True},
                ]
            return []

        def delete_target(self, target_id: str):
            self.deleted.append(target_id)
            return {}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "targets",
            "delete-inactive",
            "--by-inactive-flag",
            "--execute",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["selectionMode"] == "inactiveFlag"
    assert payload["cutoff"] is None
    assert payload["matched"] == 2
    assert payload["deleted"] == 2
    assert payload["deletedIds"] == ["inactive-a", "inactive-b"]


def test_target_filters_list(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def list_target_filters(
            self,
            limit: int = 50,
            offset: int = 0,
            q: str | None = None,
            sort: str | None = None,
        ):
            assert limit == 25
            assert offset == 10
            assert q == "name==prod*"
            assert sort == "id:DESC"
            return [{"id": 7, "name": "prod"}]

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "target-filters",
            "list",
            "--limit",
            "25",
            "--offset",
            "10",
            "--q",
            "name==prod*",
            "--sort",
            "id:DESC",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload[0]["id"] == 7


def test_target_filters_create_and_delete(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def create_target_filter(self, *, name: str, query: str):
            assert name == "prod-filter"
            assert query == "name==prod-*"
            return {"id": 8, "name": name}

        def delete_target_filter(self, filter_id: int):
            assert filter_id == 8
            return {}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    create_result = runner.invoke(
        app,
        [
            "target-filters",
            "create",
            "--name",
            "prod-filter",
            "--query",
            "name==prod-*",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert create_result.exit_code == 0
    created_payload = json.loads(create_result.stdout)
    assert created_payload["id"] == 8

    delete_result = runner.invoke(
        app,
        [
            "target-filters",
            "delete",
            "8",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert delete_result.exit_code == 0
    deleted_payload = json.loads(delete_result.stdout)
    assert deleted_payload["deleted"] is True
    assert deleted_payload["targetFilterId"] == 8


def test_rollouts_create(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def create_rollout(
            self,
            *,
            name: str,
            distribution_set_id: int,
            target_filter_query: str,
            description: str | None = None,
            amount_groups: int | None = None,
            action_type: str | None = None,
            start_at: int | None = None,
            forcetime: int | None = None,
            dynamic: bool | None = None,
        ):
            assert name == "rollout-a"
            assert distribution_set_id == 33
            assert target_filter_query == "name==prod-*"
            assert description == "Prod rollout"
            assert amount_groups == 3
            assert action_type == "forced"
            assert dynamic is True
            assert start_at is None
            assert forcetime is None
            return {"id": 88, "name": name}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "rollouts",
            "create",
            "--name",
            "rollout-a",
            "--distribution-set-id",
            "33",
            "--target-filter-query",
            "name==prod-*",
            "--description",
            "Prod rollout",
            "--amount-groups",
            "3",
            "--type",
            "forced",
            "--dynamic",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["id"] == 88


def test_deployment_get_table_output(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def get_target_assigned_distribution(self, target_id: str):
            assert target_id == "device-01"
            return {"id": 101, "type": "forced"}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "deployment",
            "get",
            "device-01",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
            "-o",
            "table",
        ],
    )
    assert result.exit_code == 0
    assert "field" in result.stdout
    assert "forced" in result.stdout


def test_deployment_assign_with_type_and_weight(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def assign_distribution_to_target(
            self,
            target_id: str,
            distribution_id: int,
            action_type: str = "forced",
            weight: int | None = None,
            offline: bool = False,
        ):
            assert target_id == "device-01"
            assert distribution_id == 300
            assert action_type == "soft"
            assert weight == 700
            assert offline is True
            return {"id": distribution_id, "type": action_type, "weight": weight}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "deployment",
            "assign",
            "device-01",
            "300",
            "--type",
            "soft",
            "--weight",
            "700",
            "--offline",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["distributionSetId"] == 300
    assert payload["assigned"]["id"] == 300


def test_deployment_history(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def list_target_actions(
            self,
            target_id: str,
            limit: int = 50,
            offset: int = 0,
            q: str | None = None,
            sort: str | None = None,
        ):
            assert target_id == "device-01"
            assert limit == 10
            assert offset == 0
            assert q == "active==true"
            assert sort == "id:DESC"
            return [{"id": 77, "type": "update", "active": True}]

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "deployment",
            "history",
            "device-01",
            "--q",
            "active==true",
            "--limit",
            "10",
            "--sort",
            "id:DESC",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload[0]["id"] == 77


def test_deployment_progress(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def get_target_action(self, target_id: str, action_id: int):
            assert target_id == "device-01"
            assert action_id == 77
            return {"id": 77, "type": "update", "active": True}

        def list_target_action_status(
            self,
            target_id: str,
            action_id: int,
            limit: int = 50,
            offset: int = 0,
            sort: str | None = None,
        ):
            assert target_id == "device-01"
            assert action_id == 77
            assert limit == 5
            assert offset == 0
            assert sort == "createdAt:DESC"
            return [{"id": 90, "type": "running"}]

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "deployment",
            "progress",
            "device-01",
            "77",
            "--limit",
            "5",
            "--sort",
            "createdAt:DESC",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["action"]["id"] == 77
    assert payload["progress"][0]["id"] == 90


def test_deployment_assign_full_flow(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        artifact = Path(tmpdir) / "deploy-artifact.fw"
        artifact.write_bytes(b"firmware")

        class FakeManagementClient:
            def __init__(
                self,
                base_url: str,
                username: str,
                password: str,
                verify_ssl: bool = True,
                timeout: float = 20.0,
                client=None,
            ) -> None:
                assert base_url == "https://mgmt.example.test"
                assert username == "admin"
                assert password == "admin"

            def create_software_module(
                self,
                *,
                name: str,
                version: str,
                module_type: str,
                description: str = "",
                vendor: str = "",
            ):
                assert name == "my-module"
                assert version == "2.3.4"
                return {"id": 99, "name": name, "vendor": vendor}

            def upload_software_module_artifact(
                self,
                software_module_id: int,
                artifact_path: Path,
                filename: str | None = None,
            ):
                assert software_module_id == 99
                assert artifact_path.name == "deploy-artifact.fw"
                return {"id": 100, "providedFilename": artifact_path.name}

            def create_distribution_set(
                self,
                *,
                name: str,
                version: str,
                distribution_type: str,
                description: str = "",
                required_migration_step: bool = False,
            ):
                assert name == "my-module"
                assert version == "2.3.4"
                return {"id": 101, "name": name, "version": version}

            def assign_software_modules_to_distribution_set(
                self,
                distribution_set_id: int,
                software_module_ids: list[int],
            ):
                assert distribution_set_id == 101
                assert software_module_ids == [99]
                return {}

            def get_distribution_set(self, distribution_set_id: int):
                assert distribution_set_id == 101
                return {"id": 101, "name": "my-module", "version": "2.3.4", "complete": True}

            def assign_distribution_to_target(
                self,
                target_id: str,
                distribution_id: int,
                action_type: str = "forced",
                weight: int | None = None,
                offline: bool = False,
            ):
                assert target_id == "device-01"
                assert distribution_id == 101
                assert action_type == "forced"
                return {"id": distribution_id, "type": action_type}

            def close(self) -> None:
                return

        monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
        result = runner.invoke(
            app,
            [
                "deployment",
                "assign",
                "device-01",
                "--artifact",
                str(artifact),
                "--module-name",
                "my-module",
                "--version",
                "2.3.4",
                "--management-url",
                "https://mgmt.example.test",
                "--username",
                "admin",
                "--password",
                "admin",
            ],
        )
        assert result.exit_code == 0
        payload = json.loads(result.stdout)
        assert payload["distributionSetId"] == 101
        assert payload["assigned"]["id"] == 101
        assert payload["created"]["softwareModuleId"] == 99


def test_modules_delete(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def delete_software_module(self, module_id: int):
            assert module_id == 15
            return {}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "modules",
            "delete",
            "15",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["softwareModuleId"] == 15
    assert payload["deleted"] is True


def test_distributions_delete(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def delete_distribution_set(self, distribution_id: int):
            assert distribution_id == 21
            return {}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "distributions",
            "delete",
            "21",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["distributionSetId"] == 21
    assert payload["deleted"] is True


def test_distributions_delete_with_modules(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"
            self.deleted_module_ids: list[int] = []

        def list_distribution_set_assigned_modules(self, distribution_id: int):
            assert distribution_id == 21
            return [{"id": 2}, {"id": 3}]

        def delete_distribution_set(self, distribution_id: int):
            assert distribution_id == 21
            return {}

        def delete_software_module(self, module_id: int):
            self.deleted_module_ids.append(module_id)
            return {}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "distributions",
            "delete",
            "21",
            "--delete-modules",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["distributionSetId"] == 21
    assert payload["deleted"] is True
    assert payload["deletedSoftwareModuleIds"] == [2, 3]


def test_targets_list_supports_oidc_token(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str | None = None,
            password: str | None = None,
            oidc_token: str | None = None,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert oidc_token == "token-123"
            assert username is None
            assert password is None

        def list_targets(self, limit: int = 50, offset: int = 0):
            return [{"controllerId": "oidc-device"}]

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "targets",
            "list",
            "--management-url",
            "https://mgmt.example.test",
            "--oidc-token",
            "token-123",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload[0]["controllerId"] == "oidc-device"


def test_distributions_create_full_flow(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        artifact = Path(tmpdir) / "test-artifact.fw"
        artifact.write_bytes(b"firmware")

        class FakeManagementClient:
            def __init__(
                self,
                base_url: str,
                username: str,
                password: str,
                verify_ssl: bool = True,
                timeout: float = 20.0,
                client=None,
            ) -> None:
                assert base_url == "https://mgmt.example.test"
                assert username == "admin"
                assert password == "admin"

            def create_software_module(
                self,
                *,
                name: str,
                version: str,
                module_type: str,
                description: str = "",
                vendor: str = "",
            ):
                assert module_type == "os"
                assert version == "1.2.3"
                assert name == "my-module"
                assert vendor == "hawkbit-cli"
                return {"id": 10, "name": name}

            def upload_software_module_artifact(
                self,
                software_module_id: int,
                artifact_path: Path,
                filename: str | None = None,
            ):
                assert software_module_id == 10
                assert artifact_path.name == "test-artifact.fw"
                assert filename == "custom.fw"
                return {"id": 20, "providedFilename": "custom.fw"}

            def create_distribution_set(
                self,
                *,
                name: str,
                version: str,
                distribution_type: str,
                description: str = "",
                required_migration_step: bool = False,
            ):
                assert distribution_type == "os"
                assert required_migration_step is True
                assert name == "my-module"
                assert version == "1.2.3"
                return {"id": 30, "name": name}

            def assign_software_modules_to_distribution_set(
                self,
                distribution_set_id: int,
                software_module_ids: list[int],
            ):
                assert distribution_set_id == 30
                assert software_module_ids == [10]
                return {}

            def get_distribution_set(self, distribution_set_id: int):
                assert distribution_set_id == 30
                return {"id": 30, "name": "dist-after", "complete": True}

            def close(self) -> None:
                return

        monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
        result = runner.invoke(
            app,
            [
                "distributions",
                "create",
                "--name",
                "ignored-for-full-flow",
                "--module-name",
                "my-module",
                "--artifact",
                str(artifact),
                "--management-url",
                "https://mgmt.example.test",
                "--username",
                "admin",
                "--password",
                "admin",
                "--version",
                "1.2.3",
                "--upload-filename",
                "custom.fw",
                "--required-migration-step",
            ],
        )
        assert result.exit_code == 0
        payload = json.loads(result.stdout)
        assert payload["softwareModuleId"] == 10
        assert payload["artifactId"] == 20
        assert payload["distributionSetId"] == 30
        assert payload["distributionSetComplete"] is True


def test_distributions_create_distribution_only(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"
            assert username == "admin"
            assert password == "admin"

        def create_distribution_set(
            self,
            *,
            name: str,
            version: str,
            distribution_type: str,
            description: str = "",
            required_migration_step: bool = False,
        ):
            assert name == "dist-only"
            assert version == "2.0.0"
            assert distribution_type == "os"
            return {"id": 40, "name": name, "version": version, "complete": False}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "distributions",
            "create",
            "--name",
            "dist-only",
            "--version",
            "2.0.0",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["distributionSetId"] == 40
    assert payload["distributionSetName"] == "dist-only"
    assert payload["distributionSetVersion"] == "2.0.0"

CREDENTIALS = [
    "--management-url",
    "https://mgmt.example.test",
    "--username",
    "admin",
    "--password",
    "admin",
]


class FakeModuleClient:
    def __init__(self, *args, **kwargs) -> None:
        self.created_sets: list[dict] = []
        self.assigned: list[tuple[int, list[int]]] = []
        FakeModuleClient.instance = self

    def create_software_module(self, *, name, version, module_type, description="", vendor=""):
        return {"id": 11, "name": name, "version": version, "type": module_type}

    def upload_software_module_artifact(self, software_module_id, artifact_path, filename=None):
        assert software_module_id == 11
        return {"id": 21, "providedFilename": filename or artifact_path.name}

    def create_distribution_set(
        self,
        *,
        name,
        version,
        distribution_type,
        description="",
        required_migration_step=False,
    ):
        self.created_sets.append({"name": name, "version": version, "type": distribution_type})
        return {"id": 31, "name": name, "version": version}

    def assign_software_modules_to_distribution_set(self, distribution_set_id, software_module_ids):
        self.assigned.append((distribution_set_id, software_module_ids))
        return {}

    def get_distribution_set(self, distribution_set_id):
        return {"id": distribution_set_id, "name": "my-set", "version": "1.0", "complete": True}

    def close(self) -> None:
        return


def test_modules_create_with_artifact(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        artifact = Path(tmpdir) / "app.bin"
        artifact.write_bytes(b"app")
        monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeModuleClient)
        result = runner.invoke(
            app,
            [
                "modules",
                "create",
                "--name",
                "my-app",
                "--version",
                "1.0",
                "--module-type",
                "application",
                "--artifact",
                str(artifact),
                *CREDENTIALS,
            ],
        )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["softwareModuleId"] == 11
    assert payload["softwareModuleType"] == "application"
    assert payload["artifactId"] == 21
    assert payload["artifactFilename"] == "app.bin"


def test_modules_create_upload_filename_requires_artifact() -> None:
    result = runner.invoke(
        app,
        [
            "modules",
            "create",
            "--name",
            "my-app",
            "--version",
            "1.0",
            "--upload-filename",
            "x.bin",
            *CREDENTIALS,
        ],
    )
    assert result.exit_code != 0


def test_distributions_create_with_existing_modules(monkeypatch) -> None:
    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeModuleClient)
    result = runner.invoke(
        app,
        [
            "distributions",
            "create",
            "--name",
            "my-set",
            "--version",
            "1.0",
            "--distribution-type",
            "os_app",
            "--module-id",
            "5",
            "--module-id",
            "6",
            *CREDENTIALS,
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["distributionSetId"] == 31
    assert payload["softwareModuleIds"] == [5, 6]
    assert payload["distributionSetComplete"] is True
    assert FakeModuleClient.instance.created_sets[0]["type"] == "os_app"
    assert FakeModuleClient.instance.assigned == [(31, [5, 6])]


def test_distributions_create_full_flow_with_existing_modules(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        artifact = Path(tmpdir) / "os.bin"
        artifact.write_bytes(b"os")
        monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeModuleClient)
        result = runner.invoke(
            app,
            [
                "distributions",
                "create",
                "--module-name",
                "my-os",
                "--artifact",
                str(artifact),
                "--version",
                "1.0",
                "--distribution-type",
                "os_app",
                "--module-id",
                "7",
                *CREDENTIALS,
            ],
        )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["softwareModuleIds"] == [11, 7]
    assert FakeModuleClient.instance.assigned == [(31, [11, 7])]


def test_distributions_add_modules(monkeypatch) -> None:
    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeModuleClient)
    result = runner.invoke(
        app,
        [
            "distributions",
            "add-modules",
            "31",
            "--module-id",
            "8",
            "--module-id",
            "9",
            *CREDENTIALS,
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["softwareModuleIds"] == [8, 9]
    assert FakeModuleClient.instance.assigned == [(31, [8, 9])]


def test_distributions_add_modules_requires_module_id() -> None:
    result = runner.invoke(app, ["distributions", "add-modules", "31", *CREDENTIALS])
    assert result.exit_code != 0


def test_targets_create(monkeypatch) -> None:
    class FakeManagementClient:
        def __init__(
            self,
            base_url: str,
            username: str,
            password: str,
            verify_ssl: bool = True,
            timeout: float = 20.0,
            client=None,
        ) -> None:
            assert base_url == "https://mgmt.example.test"

        def create_target(
            self,
            *,
            controller_id: str,
            name: str | None,
            description: str | None,
            security_token: str | None,
            group: str | None,
            target_type_id: int | None,
        ):
            assert controller_id == "dev-1"
            assert name == "Device 1"
            assert description is None
            assert security_token is None
            assert group == "europe/site-a"
            assert target_type_id is None
            return {"controllerId": controller_id, "name": name, "securityToken": "generated"}

        def close(self) -> None:
            return

    monkeypatch.setattr("hawkbit_cli.cli.HawkbitManagementClient", FakeManagementClient)
    result = runner.invoke(
        app,
        [
            "targets",
            "create",
            "dev-1",
            "--name",
            "Device 1",
            "--group",
            "europe/site-a",
            "--management-url",
            "https://mgmt.example.test",
            "--username",
            "admin",
            "--password",
            "admin",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["controllerId"] == "dev-1"
    assert payload["securityToken"] == "generated"
