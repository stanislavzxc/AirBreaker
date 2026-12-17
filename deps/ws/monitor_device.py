import os
from typing import Annotated

from fastapi import Depends, WebSocketException, status

from state import AppState, app_state


def get_app_state() -> AppState:
    return app_state


async def get_monitor_device_ws(state: Annotated[AppState, Depends(get_app_state)]) -> str:
    device = state.current_card

    if not device:
        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="No device selected",
        )

    wanted_dir = f"/sys/class/net/{device}/type"

    if not os.path.exists(wanted_dir):
        raise WebSocketException(
            code=status.WS_1011_INTERNAL_ERROR,
            reason="Interface not found",
        )

    try:
        with open(wanted_dir, "r") as file:
            code = file.read().strip()
    except OSError as e:
        raise WebSocketException(
            code=status.WS_1011_INTERNAL_ERROR,
            reason=f"FS error: {e}",
        )

    if code != "803":
        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Monitor mode required",
        )

    return device
