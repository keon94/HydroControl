# SPDX-License-Identifier: MIT
"""Parts bought in, not designed by the chassis maker: controllers found
across many chassis and brands. config/ says which a variant has and what
it enumerates as (`peripherals:`); each module here speaks to one.

    ite8233     the ITE 8233 light bar, over hidraw feature reports

The engine reaches these through the adapters the loader builds
(vendors.protocols.LightbarAdapter), never by importing them.
"""

from __future__ import annotations

from typing import Mapping

from vendors.models import UsbId

# controller name in config/ -> its module here
LIGHTBARS = ("ite8233",)


def lightbar(data: Mapping):
    """The adapter for a variant's `peripherals.lightbar`."""
    from vendors.components import ite8233
    return ite8233.Lightbar(UsbId.of(data["usb"]))


def lightbar_problems(data: Mapping, where: str) -> list[str]:
    from vendors.components import ite8233
    usb = UsbId.of(data["usb"])
    if usb.product not in ite8233.VARIANT_BYTE:
        return [f"{where}: the ITE 8233 code knows no product {usb}; it speaks "
                f"to {', '.join(f'{p:04x}' for p in ite8233.VARIANT_BYTE)}"]
    return []
