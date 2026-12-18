from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.failure import Failure
from ...models.repaired import Repaired
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/repair",
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Failure | Repaired | None:
    if response.status_code == 200:
        response_200 = Repaired.from_dict(response.json())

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
) -> Response[Failure | Repaired]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
) -> Response[Failure | Repaired]:
    """Repair

     What `make repair` does (install/repair.py), for the checks that
    failed: rebuild the module, load it, or reload a driver whose EC stopped
    listening. Only when a check has failed, so the button can't reinstall
    a healthy system by accident. The daemon is already root.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | Repaired]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient,
) -> Failure | Repaired | None:
    """Repair

     What `make repair` does (install/repair.py), for the checks that
    failed: rebuild the module, load it, or reload a driver whose EC stopped
    listening. Only when a check has failed, so the button can't reinstall
    a healthy system by accident. The daemon is already root.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | Repaired
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
) -> Response[Failure | Repaired]:
    """Repair

     What `make repair` does (install/repair.py), for the checks that
    failed: rebuild the module, load it, or reload a driver whose EC stopped
    listening. Only when a check has failed, so the button can't reinstall
    a healthy system by accident. The daemon is already root.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | Repaired]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
) -> Failure | Repaired | None:
    """Repair

     What `make repair` does (install/repair.py), for the checks that
    failed: rebuild the module, load it, or reload a driver whose EC stopped
    listening. Only when a check has failed, so the button can't reinstall
    a healthy system by accident. The daemon is already root.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | Repaired
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
