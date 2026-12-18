# SPDX-License-Identifier: GPL-3.0-or-later

from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from deps.ws import get_monitor_device_ws
from services import DosAttackService
from models import DosAttackModel, BaseResponse
dos_attack_router = APIRouter(prefix="/dos_attack", tags=["dos"])

dos_attack_service = DosAttackService()

@dos_attack_router.websocket("/ws/start")
async def start_dos_attack(ws: WebSocket, device: Annotated[str, Depends(get_monitor_device_ws)]) -> None:
    await ws.accept()
    try:
        await dos_attack_service.start()
        async for dos_response in dos_attack_service.stream_results():
            json_data : str = dos_response.model_dump_json()
            await ws.send(json_data)
    except WebSocketDisconnect:
        print("websocket was disconnected")
    finally:
        await dos_attack_service.stop()

@dos_attack_router.post("/stop", response_model=BaseResponse) 
async def stop_dos_attack():
    await dos_attack_service.stop()
    return BaseResponse(
        success=True,
        message="dos attack was stopped"
    )
