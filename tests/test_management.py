import json
from pathlib import Path

import httpx

from hawkbit_cli.management import HawkbitManagementClient


def test_list_targets_parses_hal_embedded() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/v1/targets"
        return httpx.Response(
            200,
            json={
                "_embedded": {
                    "targets": [
                        {"controllerId": "dev-1", "name": "Device 1"},
                        {"controllerId": "dev-2", "name": "Device 2"},
                    ]
                }
            },
        )

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        targets = api.list_targets()
    finally:
        api.close()
        client.close()

    assert len(targets) == 2
    assert targets[0]["controllerId"] == "dev-1"


def test_list_targets_parses_content_page() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/v1/targets"
        return httpx.Response(
            200,
            json={
                "content": [
                    {"controllerId": "dev-10", "name": "Device 10"},
                    {"controllerId": "dev-20", "name": "Device 20"},
                ],
                "total": 2,
                "size": 2,
            },
        )

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        targets = api.list_targets()
    finally:
        api.close()
        client.close()

    assert len(targets) == 2
    assert targets[0]["controllerId"] == "dev-10"


def test_get_target() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/v1/targets/device-01"
        return httpx.Response(200, json={"controllerId": "device-01"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        target = api.get_target("device-01")
    finally:
        api.close()
        client.close()

    assert target["controllerId"] == "device-01"


def test_delete_target() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        assert request.url.path == "/rest/v1/targets/device-01"
        return httpx.Response(204)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        response = api.delete_target("device-01")
    finally:
        api.close()
        client.close()

    assert response == {}


def test_list_target_filters() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/rest/v1/targetfilters"
        assert request.url.params.get("limit") == "20"
        assert request.url.params.get("offset") == "10"
        assert request.url.params.get("q") == "name==prod*"
        assert request.url.params.get("sort") == "id:DESC"
        return httpx.Response(200, json={"content": [{"id": 1, "name": "prod-filter"}]})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        filters = api.list_target_filters(limit=20, offset=10, q="name==prod*", sort="id:DESC")
    finally:
        api.close()
        client.close()

    assert filters[0]["id"] == 1


def test_get_create_delete_target_filter() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/rest/v1/targetfilters":
            payload = request.content.decode("utf-8")
            assert '"name":"prod-filter"' in payload
            assert '"query":"name==prod-*"' in payload
            return httpx.Response(201, json={"id": 7, "name": "prod-filter"})
        if request.method == "GET" and request.url.path == "/rest/v1/targetfilters/7":
            return httpx.Response(200, json={"id": 7, "name": "prod-filter"})
        if request.method == "DELETE" and request.url.path == "/rest/v1/targetfilters/7":
            return httpx.Response(204)
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        created = api.create_target_filter(name="prod-filter", query="name==prod-*")
        fetched = api.get_target_filter(7)
        deleted = api.delete_target_filter(7)
    finally:
        api.close()
        client.close()

    assert created["id"] == 7
    assert fetched["id"] == 7
    assert deleted == {}


def test_create_rollout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/rest/v1/rollouts"
        payload = request.content.decode("utf-8")
        assert '"name":"rollout-a"' in payload
        assert '"distributionSetId":33' in payload
        assert '"targetFilterQuery":"name==prod-*"' in payload
        assert '"amountGroups":3' in payload
        return httpx.Response(201, json={"id": 10, "name": "rollout-a"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        rollout = api.create_rollout(
            name="rollout-a",
            distribution_set_id=33,
            target_filter_query="name==prod-*",
            amount_groups=3,
        )
    finally:
        api.close()
        client.close()

    assert rollout["id"] == 10


def test_get_target_assigned_distribution_empty() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/v1/targets/device-01/assignedDS"
        return httpx.Response(204)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        assigned = api.get_target_assigned_distribution("device-01")
    finally:
        api.close()
        client.close()

    assert assigned == {}


def test_assign_distribution_to_target() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/v1/targets/device-01/assignedDS"
        payload = request.content.decode("utf-8")
        assert '"id":123' in payload
        assert '"type":"forced"' in payload
        assert '"weight":500' in payload
        return httpx.Response(200, json={"id": 123, "type": "forced"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        assigned = api.assign_distribution_to_target(
            target_id="device-01",
            distribution_id=123,
            action_type="forced",
            weight=500,
        )
    finally:
        api.close()
        client.close()

    assert assigned["id"] == 123


def test_remove_target_assignment() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        assert request.url.path == "/rest/v1/targets/device-01/assignedDS"
        return httpx.Response(204)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        result = api.remove_target_assignment("device-01")
    finally:
        api.close()
        client.close()

    assert result == {}


def test_list_target_actions_with_query_and_sort() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/rest/v1/targets/device-01/actions"
        assert request.url.params.get("limit") == "20"
        assert request.url.params.get("offset") == "10"
        assert request.url.params.get("q") == "active==true"
        assert request.url.params.get("sort") == "id:DESC"
        return httpx.Response(200, json={"content": [{"id": 44, "active": True}]})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        actions = api.list_target_actions(
            "device-01",
            limit=20,
            offset=10,
            q="active==true",
            sort="id:DESC",
        )
    finally:
        api.close()
        client.close()

    assert actions[0]["id"] == 44


def test_get_target_action_and_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/rest/v1/targets/device-01/actions/44":
            return httpx.Response(200, json={"id": 44, "type": "update"})
        if (
            request.method == "GET"
            and request.url.path == "/rest/v1/targets/device-01/actions/44/status"
        ):
            assert request.url.params.get("limit") == "5"
            assert request.url.params.get("offset") == "0"
            assert request.url.params.get("sort") == "createdAt:DESC"
            return httpx.Response(
                200,
                json={"content": [{"id": 101, "type": "running", "messages": ["downloading"]}]},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        action = api.get_target_action("device-01", 44)
        status = api.list_target_action_status(
            "device-01",
            44,
            limit=5,
            offset=0,
            sort="createdAt:DESC",
        )
    finally:
        api.close()
        client.close()

    assert action["id"] == 44
    assert status[0]["id"] == 101


def test_create_software_module_returns_first_item() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/v1/softwaremodules"
        payload = request.content.decode("utf-8")
        assert '"name":"module-a"' in payload
        assert '"version":"1.0.0"' in payload
        assert '"type":"os"' in payload
        return httpx.Response(201, json=[{"id": 11, "name": "module-a"}])

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        module = api.create_software_module(name="module-a", version="1.0.0", module_type="os")
    finally:
        api.close()
        client.close()

    assert module["id"] == 11


def test_upload_software_module_artifact() -> None:
    artifact = Path("/tmp/hawkbit-test-artifact.bin")
    artifact.write_bytes(b"test-bytes")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/v1/softwaremodules/11/artifacts"
        assert request.method == "POST"
        assert "multipart/form-data" in request.headers["content-type"]
        assert b"hawkbit-test-artifact.bin" in request.content
        return httpx.Response(201, json={"id": 22, "providedFilename": "hawkbit-test-artifact.bin"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        uploaded = api.upload_software_module_artifact(11, artifact)
    finally:
        api.close()
        client.close()
        artifact.unlink(missing_ok=True)

    assert uploaded["id"] == 22


def test_create_distribution_set_and_assign_module() -> None:
    calls = {"post_count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/v1/distributionsets" and request.method == "POST":
            calls["post_count"] += 1
            payload = request.content.decode("utf-8")
            assert '"name":"ds-a"' in payload
            assert '"type":"os"' in payload
            return httpx.Response(201, json=[{"id": 33, "name": "ds-a"}])
        if (
            request.url.path == "/rest/v1/distributionsets/33/assignedSM"
            and request.method == "POST"
        ):
            calls["post_count"] += 1
            assert request.content.decode("utf-8") == '[{"id":11}]'
            return httpx.Response(204)
        if request.url.path == "/rest/v1/distributionsets/33" and request.method == "GET":
            return httpx.Response(200, json={"id": 33, "complete": True})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        ds = api.create_distribution_set(name="ds-a", version="1.0.0", distribution_type="os")
        api.assign_software_modules_to_distribution_set(33, [11])
        current = api.get_distribution_set(33)
    finally:
        api.close()
        client.close()

    assert calls["post_count"] == 2
    assert ds["id"] == 33
    assert current["complete"] is True


def test_delete_software_module() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        assert request.url.path == "/rest/v1/softwaremodules/11"
        return httpx.Response(204)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        response = api.delete_software_module(11)
    finally:
        api.close()
        client.close()

    assert response == {}


def test_delete_distribution_set() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        assert request.url.path == "/rest/v1/distributionsets/22"
        return httpx.Response(204)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        response = api.delete_distribution_set(22)
    finally:
        api.close()
        client.close()

    assert response == {}


def test_list_distribution_set_assigned_modules() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/rest/v1/distributionsets/22/assignedSM"
        return httpx.Response(200, json={"content": [{"id": 11}, {"id": 12}]})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        modules = api.list_distribution_set_assigned_modules(22)
    finally:
        api.close()
        client.close()

    assert [m["id"] for m in modules] == [11, 12]


def test_oidc_token_authentication_header() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/rest/v1/targets"
        assert request.headers.get("authorization") == "Bearer token-abc"
        return httpx.Response(200, json={"content": []})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        oidc_token="token-abc",
        client=client,
    )
    try:
        targets = api.list_targets()
    finally:
        api.close()
        client.close()

    assert targets == []


def test_list_software_modules_and_distributions_with_query() -> None:
    seen: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, request.url.params.get("q")))
        return httpx.Response(200, json={"content": [{"id": 1}]})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        assert api.list_software_modules(q="name==my-app") == [{"id": 1}]
        assert api.list_distributions(q="version==1.*") == [{"id": 1}]
        api.list_software_modules()
    finally:
        api.close()
        client.close()

    assert seen == [
        ("/rest/v1/softwaremodules", "name==my-app"),
        ("/rest/v1/distributionsets", "version==1.*"),
        ("/rest/v1/softwaremodules", None),
    ]


def test_create_target_lets_hawkbit_generate_the_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/rest/v1/targets"
        payload = json.loads(request.content)
        assert payload == [{"controllerId": "dev-1", "name": "dev-1"}]
        return httpx.Response(
            201,
            json=[{"controllerId": "dev-1", "name": "dev-1", "securityToken": "generated"}],
        )

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        created = api.create_target(controller_id="dev-1")
    finally:
        api.close()
        client.close()

    assert created["securityToken"] == "generated"


def test_create_target_with_all_fields() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload == [
            {
                "controllerId": "dev-1",
                "name": "Device 1",
                "description": "lab bench",
                "securityToken": "secret",
                "group": "europe/site-a",
                "targetType": 3,
            }
        ]
        return httpx.Response(201, json=payload)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(base_url="https://example.test", transport=transport)
    api = HawkbitManagementClient(
        base_url="https://example.test",
        username="admin",
        password="admin",
        client=client,
    )
    try:
        created = api.create_target(
            controller_id="dev-1",
            name="Device 1",
            description="lab bench",
            security_token="secret",
            group="europe/site-a",
            target_type_id=3,
        )
    finally:
        api.close()
        client.close()

    assert created["name"] == "Device 1"
