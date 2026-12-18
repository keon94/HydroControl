from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.failure import Failure
from ...models.telemetry import Telemetry
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    gpu: int | Unset = 0,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["gpu"] = gpu

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/telemetry",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Failure | Telemetry | None:
    if response.status_code == 200:
        response_200 = Telemetry.from_dict(response.json())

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
) -> Response[Failure | Telemetry]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    gpu: int | Unset = 0,
) -> Response[Failure | Telemetry]:
    """Telemetry

     The readings, with the count of presets put in force, the fan
    curves' changes, the cooling and the power source, so an open window
    sees a button press, the curves read or written, the dock connecting
    or the machine unplugged within a second rather than at its next full
    refresh. `gpu=1` adds the GPU's figures.

    Args:
        gpu (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | Telemetry]
    """

    kwargs = _get_kwargs(
        gpu=gpu,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    gpu: int | Unset = 0,
) -> Failure | Telemetry | None:
    """Telemetry

     The readings, with the count of presets put in force, the fan
    curves' changes, the cooling and the power source, so an open window
    sees a button press, the curves read or written, the dock connecting
    or the machine unplugged within a second rather than at its next full
    refresh. `gpu=1` adds the GPU's figures.

    Args:
        gpu (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | Telemetry
    """

    return sync_detailed(
        client=client,
        gpu=gpu,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    gpu: int | Unset = 0,
) -> Response[Failure | Telemetry]:
    """Telemetry

     The readings, with the count of presets put in force, the fan
    curves' changes, the cooling and the power source, so an open window
    sees a button press, the curves read or written, the dock connecting
    or the machine unplugged within a second rather than at its next full
    refresh. `gpu=1` adds the GPU's figures.

    Args:
        gpu (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Failure | Telemetry]
    """

    kwargs = _get_kwargs(
        gpu=gpu,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    gpu: int | Unset = 0,
) -> Failure | Telemetry | None:
    """Telemetry

     The readings, with the count of presets put in force, the fan
    curves' changes, the cooling and the power source, so an open window
    sees a button press, the curves read or written, the dock connecting
    or the machine unplugged within a second rather than at its next full
    refresh. `gpu=1` adds the GPU's figures.

    Args:
        gpu (int | Unset):  Default: 0.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Failure | Telemetry
    """

    return (
        await asyncio_detailed(
            client=client,
            gpu=gpu,
        )
    ).parsed
