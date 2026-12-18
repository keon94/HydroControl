from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.failure import Failure
from ...models.preset_edited import PresetEdited
from ...models.preset_save import PresetSave
from ...types import Response


def _get_kwargs(
    *,
    body: PresetSave,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/presets/save",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Failure | PresetEdited | None:
    if response.status_code == 200:
        response_200 = PresetEdited.from_dict(response.json())

        return response_200

    if 400 <= response.status_code <= 499:
        response_4xx = Failure.from_dict(response.json())

        return response_4xx

    if 500 <= response.status_code <= 599:
        response_5xx = Failure.from_dict(response.json())

        return response_5xx

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[Failure | PresetEdited]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    body: PresetSave,
) -> Response[Failure | PresetEdited]:
    """Save Preset

    Args:
        body (PresetSave): A preset saved: `id` to update one, else a new one named `name`.
            With `base`, these settings; without, what's in force. `variants`:
            settings for some coolings, by id; else for `cooling` if named.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | PresetEdited]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient,
    body: PresetSave,
) -> Failure | PresetEdited | None:
    """Save Preset

    Args:
        body (PresetSave): A preset saved: `id` to update one, else a new one named `name`.
            With `base`, these settings; without, what's in force. `variants`:
            settings for some coolings, by id; else for `cooling` if named.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | PresetEdited
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    body: PresetSave,
) -> Response[Failure | PresetEdited]:
    """Save Preset

    Args:
        body (PresetSave): A preset saved: `id` to update one, else a new one named `name`.
            With `base`, these settings; without, what's in force. `variants`:
            settings for some coolings, by id; else for `cooling` if named.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | PresetEdited]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    body: PresetSave,
) -> Failure | PresetEdited | None:
    """Save Preset

    Args:
        body (PresetSave): A preset saved: `id` to update one, else a new one named `name`.
            With `base`, these settings; without, what's in force. `variants`:
            settings for some coolings, by id; else for `cooling` if named.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | PresetEdited
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
