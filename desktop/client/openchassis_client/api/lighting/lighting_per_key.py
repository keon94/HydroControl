from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.failure import Failure
from ...models.per_key import PerKey
from ...models.per_key_applied import PerKeyApplied
from ...types import Response


def _get_kwargs(
    *,
    body: PerKey,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/rgb/perkey",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Failure | PerKeyApplied | None:
    if response.status_code == 200:
        response_200 = PerKeyApplied.from_dict(response.json())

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
) -> Response[Failure | PerKeyApplied]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    body: PerKey,
) -> Response[Failure | PerKeyApplied]:
    """Per Key

    Args:
        body (PerKey): Colours by key id ("#RRGGBB"); `correct`: through the keyboard's
            colour correction; `save`: kept by the keyboard.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | PerKeyApplied]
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
    body: PerKey,
) -> Failure | PerKeyApplied | None:
    """Per Key

    Args:
        body (PerKey): Colours by key id ("#RRGGBB"); `correct`: through the keyboard's
            colour correction; `save`: kept by the keyboard.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | PerKeyApplied
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    body: PerKey,
) -> Response[Failure | PerKeyApplied]:
    """Per Key

    Args:
        body (PerKey): Colours by key id ("#RRGGBB"); `correct`: through the keyboard's
            colour correction; `save`: kept by the keyboard.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | PerKeyApplied]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    body: PerKey,
) -> Failure | PerKeyApplied | None:
    """Per Key

    Args:
        body (PerKey): Colours by key id ("#RRGGBB"); `correct`: through the keyboard's
            colour correction; `save`: kept by the keyboard.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | PerKeyApplied
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
