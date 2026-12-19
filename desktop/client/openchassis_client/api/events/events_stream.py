from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.changed_event import ChangedEvent
from ...models.failure import Failure
from ...models.stats_event import StatsEvent
from ...models.telemetry_event import TelemetryEvent
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    telemetry: bool | Unset = True,
    gpu: bool | Unset = False,
    stats: None | str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["telemetry"] = telemetry

    params["gpu"] = gpu

    json_stats: None | str | Unset
    if isinstance(stats, Unset):
        json_stats = UNSET
    else:
        json_stats = stats
    params["stats"] = json_stats

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/events",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> ChangedEvent | StatsEvent | TelemetryEvent | Failure | None:
    if response.status_code == 200:

        def _parse_response_200(
            data: object,
        ) -> ChangedEvent | StatsEvent | TelemetryEvent:
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                response_200_type_0 = TelemetryEvent.from_dict(data)

                return response_200_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                response_200_type_1 = StatsEvent.from_dict(data)

                return response_200_type_1
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            if not isinstance(data, dict):
                raise TypeError()
            response_200_type_2 = ChangedEvent.from_dict(data)

            return response_200_type_2

        response_200 = _parse_response_200(response.text)

        return response_200

    if 400 <= response.status_code <= 499:
        response_4xx = Failure.from_dict(response.text)

        return response_4xx

    if 500 <= response.status_code <= 599:
        response_5xx = Failure.from_dict(response.text)

        return response_5xx

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[ChangedEvent | StatsEvent | TelemetryEvent | Failure]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    telemetry: bool | Unset = True,
    gpu: bool | Unset = False,
    stats: None | str | Unset = UNSET,
) -> Response[ChangedEvent | StatsEvent | TelemetryEvent | Failure]:
    """Stream

     Every part on connecting, then the readings once a sample (`gpu`:
    with the GPU's), the figures `stats` names (comma-separated; empty for
    all, absent for none) and each change, until the client goes or the
    daemon stops.

    Args:
        telemetry (bool | Unset):  Default: True.
        gpu (bool | Unset):  Default: False.
        stats (None | str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[ChangedEvent | StatsEvent | TelemetryEvent | Failure]
    """

    kwargs = _get_kwargs(
        telemetry=telemetry,
        gpu=gpu,
        stats=stats,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    telemetry: bool | Unset = True,
    gpu: bool | Unset = False,
    stats: None | str | Unset = UNSET,
) -> ChangedEvent | StatsEvent | TelemetryEvent | Failure | None:
    """Stream

     Every part on connecting, then the readings once a sample (`gpu`:
    with the GPU's), the figures `stats` names (comma-separated; empty for
    all, absent for none) and each change, until the client goes or the
    daemon stops.

    Args:
        telemetry (bool | Unset):  Default: True.
        gpu (bool | Unset):  Default: False.
        stats (None | str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        ChangedEvent | StatsEvent | TelemetryEvent | Failure
    """

    return sync_detailed(
        client=client,
        telemetry=telemetry,
        gpu=gpu,
        stats=stats,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    telemetry: bool | Unset = True,
    gpu: bool | Unset = False,
    stats: None | str | Unset = UNSET,
) -> Response[ChangedEvent | StatsEvent | TelemetryEvent | Failure]:
    """Stream

     Every part on connecting, then the readings once a sample (`gpu`:
    with the GPU's), the figures `stats` names (comma-separated; empty for
    all, absent for none) and each change, until the client goes or the
    daemon stops.

    Args:
        telemetry (bool | Unset):  Default: True.
        gpu (bool | Unset):  Default: False.
        stats (None | str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[ChangedEvent | StatsEvent | TelemetryEvent | Failure]
    """

    kwargs = _get_kwargs(
        telemetry=telemetry,
        gpu=gpu,
        stats=stats,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    telemetry: bool | Unset = True,
    gpu: bool | Unset = False,
    stats: None | str | Unset = UNSET,
) -> ChangedEvent | StatsEvent | TelemetryEvent | Failure | None:
    """Stream

     Every part on connecting, then the readings once a sample (`gpu`:
    with the GPU's), the figures `stats` names (comma-separated; empty for
    all, absent for none) and each change, until the client goes or the
    daemon stops.

    Args:
        telemetry (bool | Unset):  Default: True.
        gpu (bool | Unset):  Default: False.
        stats (None | str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        ChangedEvent | StatsEvent | TelemetryEvent | Failure
    """

    return (
        await asyncio_detailed(
            client=client,
            telemetry=telemetry,
            gpu=gpu,
            stats=stats,
        )
    ).parsed
