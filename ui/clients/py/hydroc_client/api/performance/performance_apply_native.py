from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.failure import Failure
from ...models.native_applied import NativeApplied
from ...models.native_choice import NativeChoice
from ...types import Response


def _get_kwargs(
    *,
    body: NativeChoice,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/native",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Failure | NativeApplied | None:
    if response.status_code == 200:
        response_200 = NativeApplied.from_dict(response.json())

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
) -> Response[Failure | NativeApplied]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    body: NativeChoice,
) -> Response[Failure | NativeApplied]:
    """Apply Native

     Hand the machine to the EC in one of its own modes.

    Args:
        body (NativeChoice): Hand the machine to the EC in `mode`; `boost`, if given, with it.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | NativeApplied]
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
    body: NativeChoice,
) -> Failure | NativeApplied | None:
    """Apply Native

     Hand the machine to the EC in one of its own modes.

    Args:
        body (NativeChoice): Hand the machine to the EC in `mode`; `boost`, if given, with it.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | NativeApplied
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    body: NativeChoice,
) -> Response[Failure | NativeApplied]:
    """Apply Native

     Hand the machine to the EC in one of its own modes.

    Args:
        body (NativeChoice): Hand the machine to the EC in `mode`; `boost`, if given, with it.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | NativeApplied]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    body: NativeChoice,
) -> Failure | NativeApplied | None:
    """Apply Native

     Hand the machine to the EC in one of its own modes.

    Args:
        body (NativeChoice): Hand the machine to the EC in `mode`; `boost`, if given, with it.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | NativeApplied
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
