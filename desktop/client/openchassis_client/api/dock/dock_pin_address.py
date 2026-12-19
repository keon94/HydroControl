from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.dock import Dock
from ...models.dock_address import DockAddress
from ...models.failure import Failure
from ...types import Response


def _get_kwargs(
    *,
    body: DockAddress,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/dock/address",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Dock | Failure | None:
    if response.status_code == 200:
        response_200 = Dock.from_dict(response.json())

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
) -> Response[Dock | Failure]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    body: DockAddress,
) -> Response[Dock | Failure]:
    """Pin Address

     Pin the dock's Bluetooth address, or with none unpin it. Kept across
    restarts; connected to another address, the link moves to this one.

    Args:
        body (DockAddress): The dock's Bluetooth address to pin, XX:XX:XX:XX:XX:XX in hex
            digits; None unpins it, and the link finds the dock itself.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Dock | Failure]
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
    body: DockAddress,
) -> Dock | Failure | None:
    """Pin Address

     Pin the dock's Bluetooth address, or with none unpin it. Kept across
    restarts; connected to another address, the link moves to this one.

    Args:
        body (DockAddress): The dock's Bluetooth address to pin, XX:XX:XX:XX:XX:XX in hex
            digits; None unpins it, and the link finds the dock itself.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Dock | Failure
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    body: DockAddress,
) -> Response[Dock | Failure]:
    """Pin Address

     Pin the dock's Bluetooth address, or with none unpin it. Kept across
    restarts; connected to another address, the link moves to this one.

    Args:
        body (DockAddress): The dock's Bluetooth address to pin, XX:XX:XX:XX:XX:XX in hex
            digits; None unpins it, and the link finds the dock itself.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Dock | Failure]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    body: DockAddress,
) -> Dock | Failure | None:
    """Pin Address

     Pin the dock's Bluetooth address, or with none unpin it. Kept across
    restarts; connected to another address, the link moves to this one.

    Args:
        body (DockAddress): The dock's Bluetooth address to pin, XX:XX:XX:XX:XX:XX in hex
            digits; None unpins it, and the link finds the dock itself.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Dock | Failure
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
