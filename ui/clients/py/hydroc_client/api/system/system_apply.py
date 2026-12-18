from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.applied import Applied
from ...models.apply import Apply
from ...models.failure import Failure
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    body: Apply | None | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/apply",
    }

    if isinstance(body, Apply):
        _kwargs["json"] = body.to_dict()
    else:
        _kwargs["json"] = body

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Applied | Failure | None:
    if response.status_code == 200:
        response_200 = Applied.from_dict(response.json())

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
) -> Response[Applied | Failure]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient,
    body: Apply | None | Unset = UNSET,
) -> Response[Applied | Failure]:
    """Apply

     Bring the hardware to `settings`, or to the saved profile.
    With `persist`, a change of intent: applied against the profile it
    replaces, so a group handed back to the system is released, and
    recorded in it, as the hardware holds it, else drift() would report
    the user's own change and Re-apply would undo it. Without, Re-apply:
    the hardware restored to the profile, which stays as it is.

    Args:
        body (Apply | None | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Applied | Failure]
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
    body: Apply | None | Unset = UNSET,
) -> Applied | Failure | None:
    """Apply

     Bring the hardware to `settings`, or to the saved profile.
    With `persist`, a change of intent: applied against the profile it
    replaces, so a group handed back to the system is released, and
    recorded in it, as the hardware holds it, else drift() would report
    the user's own change and Re-apply would undo it. Without, Re-apply:
    the hardware restored to the profile, which stays as it is.

    Args:
        body (Apply | None | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Applied | Failure
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient,
    body: Apply | None | Unset = UNSET,
) -> Response[Applied | Failure]:
    """Apply

     Bring the hardware to `settings`, or to the saved profile.
    With `persist`, a change of intent: applied against the profile it
    replaces, so a group handed back to the system is released, and
    recorded in it, as the hardware holds it, else drift() would report
    the user's own change and Re-apply would undo it. Without, Re-apply:
    the hardware restored to the profile, which stays as it is.

    Args:
        body (Apply | None | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Applied | Failure]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient,
    body: Apply | None | Unset = UNSET,
) -> Applied | Failure | None:
    """Apply

     Bring the hardware to `settings`, or to the saved profile.
    With `persist`, a change of intent: applied against the profile it
    replaces, so a group handed back to the system is released, and
    recorded in it, as the hardware holds it, else drift() would report
    the user's own change and Re-apply would undo it. Without, Re-apply:
    the hardware restored to the profile, which stays as it is.

    Args:
        body (Apply | None | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Applied | Failure
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
