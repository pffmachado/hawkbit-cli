from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import httpx


class HawkbitManagementClient:
    def __init__(
        self,
        base_url: str,
        username: str | None = None,
        password: str | None = None,
        oidc_token: str | None = None,
        verify_ssl: bool = True,
        timeout: float = 20.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        headers = {"Accept": "application/json"}
        auth: tuple[str, str] | None = None
        if oidc_token:
            headers["Authorization"] = f"Bearer {oidc_token}"
        else:
            if not username or not password:
                raise ValueError("username and password are required when oidc_token is not set")
            auth = (username, password)
        if client is None:
            self._client = httpx.Client(
                base_url=self._base_url,
                auth=auth,
                headers=headers,
                timeout=timeout,
                verify=verify_ssl,
            )
        else:
            self._client = client
            self._client.headers.update({"Accept": "application/json"})
            if oidc_token:
                self._client.headers.update({"Authorization": f"Bearer {oidc_token}"})
            elif auth is not None:
                self._client.auth = auth
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self._client.get(path, params=params)
        if response.status_code == 204:
            return {}
        response.raise_for_status()
        return response.json()

    def _post(
        self,
        path: str,
        payload: dict[str, Any] | list[dict[str, Any]],
        params: dict[str, Any] | None = None,
    ) -> Any:
        response = self._client.post(path, json=payload, params=params)
        if response.status_code == 204:
            return {}
        response.raise_for_status()
        if not response.content:
            return {}
        return response.json()

    def _post_multipart(
        self,
        path: str,
        file_path: Path,
        filename: str | None = None,
    ) -> dict[str, Any]:
        with file_path.open("rb") as file_obj:
            files = {"file": (filename or file_path.name, file_obj, "application/octet-stream")}
            params = {"filename": filename} if filename else None
            response = self._client.post(path, files=files, params=params)
        if response.status_code == 204:
            return {}
        response.raise_for_status()
        return response.json() if response.content else {}

    def _delete(self, path: str) -> dict[str, Any]:
        response = self._client.delete(path)
        if response.status_code == 204:
            return {}
        response.raise_for_status()
        if not response.content:
            return {}
        return response.json()

    @staticmethod
    def _extract_items(data: Any) -> list[dict[str, Any]]:
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if not isinstance(data, dict):
            return []
        content = data.get("content")
        if isinstance(content, list):
            return [item for item in content if isinstance(item, dict)]

        embedded = data.get("_embedded")
        if not embedded or not isinstance(embedded, dict):
            return []
        for value in embedded.values():
            if isinstance(value, Iterable) and not isinstance(value, (str, bytes, dict)):
                return [item for item in value if isinstance(item, dict)]
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        return []

    def list_targets(self, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        data = self._get("/rest/v1/targets", params={"limit": limit, "offset": offset})
        return self._extract_items(data)

    def get_target(self, target_id: str) -> dict[str, Any]:
        return self._get(f"/rest/v1/targets/{target_id}")

    def create_target(
        self,
        *,
        controller_id: str,
        name: str | None = None,
        description: str | None = None,
        security_token: str | None = None,
        group: str | None = None,
        target_type_id: int | None = None,
    ) -> dict[str, Any]:
        # hawkBit generates the security token when none is given
        target: dict[str, Any] = {"controllerId": controller_id, "name": name or controller_id}
        optional = {
            "description": description,
            "securityToken": security_token,
            "group": group,
            "targetType": target_type_id,
        }
        target.update({key: value for key, value in optional.items() if value is not None})
        return self._first_item(self._post("/rest/v1/targets", [target]))

    def delete_target(self, target_id: str) -> dict[str, Any]:
        return self._delete(f"/rest/v1/targets/{target_id}")

    def list_target_filters(
        self,
        limit: int = 50,
        offset: int = 0,
        q: str | None = None,
        sort: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if q:
            params["q"] = q
        if sort:
            params["sort"] = sort
        data = self._get("/rest/v1/targetfilters", params=params)
        return self._extract_items(data)

    def get_target_filter(self, filter_id: int) -> dict[str, Any]:
        return self._get(f"/rest/v1/targetfilters/{filter_id}")

    def create_target_filter(self, *, name: str, query: str) -> dict[str, Any]:
        payload = {"name": name, "query": query}
        result = self._post("/rest/v1/targetfilters", payload)
        if isinstance(result, dict):
            return result
        return {}

    def delete_target_filter(self, filter_id: int) -> dict[str, Any]:
        return self._delete(f"/rest/v1/targetfilters/{filter_id}")

    def list_distributions(
        self,
        limit: int = 50,
        offset: int = 0,
        q: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if q:
            params["q"] = q
        data = self._get("/rest/v1/distributionsets", params=params)
        return self._extract_items(data)

    def delete_distribution_set(self, distribution_set_id: int) -> dict[str, Any]:
        return self._delete(f"/rest/v1/distributionsets/{distribution_set_id}")

    def list_distribution_set_assigned_modules(
        self,
        distribution_set_id: int,
    ) -> list[dict[str, Any]]:
        data = self._get(f"/rest/v1/distributionsets/{distribution_set_id}/assignedSM")
        return self._extract_items(data)

    def list_software_modules(
        self,
        limit: int = 50,
        offset: int = 0,
        q: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if q:
            params["q"] = q
        data = self._get("/rest/v1/softwaremodules", params=params)
        return self._extract_items(data)

    def delete_software_module(self, software_module_id: int) -> dict[str, Any]:
        return self._delete(f"/rest/v1/softwaremodules/{software_module_id}")

    def list_rollouts(self, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        data = self._get("/rest/v1/rollouts", params={"limit": limit, "offset": offset})
        return self._extract_items(data)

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
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": name,
            "distributionSetId": distribution_set_id,
            "targetFilterQuery": target_filter_query,
        }
        if description is not None:
            payload["description"] = description
        if amount_groups is not None:
            payload["amountGroups"] = amount_groups
        if action_type is not None:
            payload["type"] = action_type
        if start_at is not None:
            payload["startAt"] = start_at
        if forcetime is not None:
            payload["forcetime"] = forcetime
        if dynamic is not None:
            payload["dynamic"] = dynamic
        result = self._post("/rest/v1/rollouts", payload)
        if isinstance(result, dict):
            return result
        return {}

    def get_target_assigned_distribution(self, target_id: str) -> dict[str, Any]:
        return self._get(f"/rest/v1/targets/{target_id}/assignedDS")

    def list_target_actions(
        self,
        target_id: str,
        limit: int = 50,
        offset: int = 0,
        q: str | None = None,
        sort: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if q:
            params["q"] = q
        if sort:
            params["sort"] = sort
        data = self._get(f"/rest/v1/targets/{target_id}/actions", params=params)
        return self._extract_items(data)

    def get_target_action(self, target_id: str, action_id: int) -> dict[str, Any]:
        return self._get(f"/rest/v1/targets/{target_id}/actions/{action_id}")

    def list_target_action_status(
        self,
        target_id: str,
        action_id: int,
        limit: int = 50,
        offset: int = 0,
        sort: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if sort:
            params["sort"] = sort
        data = self._get(
            f"/rest/v1/targets/{target_id}/actions/{action_id}/status",
            params=params,
        )
        return self._extract_items(data)

    def assign_distribution_to_target(
        self,
        target_id: str,
        distribution_id: int,
        action_type: str = "forced",
        weight: int | None = None,
        offline: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"id": distribution_id, "type": action_type}
        if weight is not None:
            payload["weight"] = weight
        params = {"offline": "true"} if offline else None
        return self._post(f"/rest/v1/targets/{target_id}/assignedDS", payload, params=params)

    def remove_target_assignment(self, target_id: str) -> dict[str, Any]:
        return self._delete(f"/rest/v1/targets/{target_id}/assignedDS")

    @staticmethod
    def _first_item(payload: Any) -> dict[str, Any]:
        if isinstance(payload, list) and payload and isinstance(payload[0], dict):
            return payload[0]
        if isinstance(payload, dict):
            return payload
        return {}

    def create_software_module(
        self,
        *,
        name: str,
        version: str,
        module_type: str,
        description: str = "",
        vendor: str = "",
    ) -> dict[str, Any]:
        payload = [
            {
                "name": name,
                "version": version,
                "type": module_type,
                "description": description,
                "vendor": vendor,
            }
        ]
        return self._first_item(self._post("/rest/v1/softwaremodules", payload))

    def upload_software_module_artifact(
        self,
        software_module_id: int,
        artifact_path: Path,
        filename: str | None = None,
    ) -> dict[str, Any]:
        return self._post_multipart(
            f"/rest/v1/softwaremodules/{software_module_id}/artifacts",
            file_path=artifact_path,
            filename=filename,
        )

    def create_distribution_set(
        self,
        *,
        name: str,
        version: str,
        distribution_type: str,
        description: str = "",
        required_migration_step: bool = False,
    ) -> dict[str, Any]:
        payload = [
            {
                "name": name,
                "version": version,
                "type": distribution_type,
                "description": description,
                "requiredMigrationStep": required_migration_step,
            }
        ]
        return self._first_item(self._post("/rest/v1/distributionsets", payload))

    def assign_software_modules_to_distribution_set(
        self,
        distribution_set_id: int,
        software_module_ids: list[int],
    ) -> dict[str, Any]:
        payload = [{"id": module_id} for module_id in software_module_ids]
        result = self._post(f"/rest/v1/distributionsets/{distribution_set_id}/assignedSM", payload)
        if isinstance(result, dict):
            return result
        return {}

    def get_distribution_set(self, distribution_set_id: int) -> dict[str, Any]:
        return self._get(f"/rest/v1/distributionsets/{distribution_set_id}")