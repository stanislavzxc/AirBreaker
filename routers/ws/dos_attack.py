from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from deps.ws import get_monitor_device_ws
from services import DosAttackService
from models import BaseResponse

dos_attack_router = APIRouter(prefix="/dos_attack", tags=["dos"])

_dos_attack_service: DosAttackService | None = None


def get_dos_attack_service() -> DosAttackService:
    global _dos_attack_service
    if _dos_attack_service is None:
        _dos_attack_service = DosAttackService()
    return _dos_attack_service


@dos_attack_router.websocket("/ws/start")
async def start_dos_attack(
    ws: WebSocket,
    device: Annotated[str, Depends(get_monitor_device_ws)],
    service: Annotated[DosAttackService, Depends(get_dos_attack_service)],
) -> None:
    await ws.accept()
    try:
        await service.start()
        async for dos_response in service.stream_results():
            json_data: str = dos_response.model_dump_json()
            await ws.send_text(json_data)
    except WebSocketDisconnect:
        print("websocket was disconnected")
    finally:
        await service.stop()


@dos_attack_router.post("/stop", response_model=BaseResponse)
async def stop_dos_attack(
    service: Annotated[DosAttackService, Depends(get_dos_attack_service)],
):
    await service.stop()
    return BaseResponse(
        success=True,
        message="dos attack was stopped",
    )
