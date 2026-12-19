from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.failure import Failure
from ...models.lightbar import Lightbar
from ...models.lightbar_applied import LightbarApplied
from ...types import Response


def _get_kwargs(
    *,
    body: Lightbar,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/rgb/lightbar",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Failure | LightbarApplied | None:
    if response.status_code == 200:
        response_200 = LightbarApplied.from_dict(response.json())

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
) -> Response[Failure | LightbarApplied]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    body: Lightbar,
) -> Response[Failure | LightbarApplied]:
    """Lightbar

     The bar set, and recorded as intent, as /api/apply does: it is
    volatile and reports nothing back, so the profile is the only place the
    setting survives a power cycle.

    Args:
        body (Lightbar):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | LightbarApplied]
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
    body: Lightbar,
) -> Failure | LightbarApplied | None:
    """Lightbar

     The bar set, and recorded as intent, as /api/apply does: it is
    volatile and reports nothing back, so the profile is the only place the
    setting survives a power cycle.

    Args:
        body (Lightbar):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | LightbarApplied
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    body: Lightbar,
) -> Response[Failure | LightbarApplied]:
    """Lightbar

     The bar set, and recorded as intent, as /api/apply does: it is
    volatile and reports nothing back, so the profile is the only place the
    setting survives a power cycle.

    Args:
        body (Lightbar):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | LightbarApplied]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    body: Lightbar,
) -> Failure | LightbarApplied | None:
    """Lightbar

     The bar set, and recorded as intent, as /api/apply does: it is
    volatile and reports nothing back, so the profile is the only place the
    setting survives a power cycle.

    Args:
        body (Lightbar):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | LightbarApplied
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
