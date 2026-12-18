import pytest
from fastapi import FastAPI, WebSocketDisconnect, WebSocketException, status
from fastapi.testclient import TestClient

from models import DosAttackModel
from routers.ws.dos_attack import (
    dos_attack_router,
    get_dos_attack_service,
    get_monitor_device_ws,
)


@pytest.fixture
def mock_service(mocker):
    service = mocker.MagicMock()
    service.start = mocker.AsyncMock()
    service.stop = mocker.AsyncMock()

    async def fake_stream():
        yield DosAttackModel(
            type="dos_status",
            running=True,
            packets_sent=10,
            errors=0,
            last_error=None,
            ts=1700000000,
        )

    service.stream_results = mocker.MagicMock(side_effect=fake_stream)
    return service


@pytest.fixture
def client(mock_service):
    app = FastAPI()
    app.include_router(dos_attack_router)
    app.dependency_overrides[get_monitor_device_ws] = lambda: "wlan0mon"
    app.dependency_overrides[get_dos_attack_service] = lambda: mock_service
    return TestClient(app)


def test_ws_start_streams_data_and_stops_on_disconnect(client, mock_service):
    with client.websocket_connect("/dos_attack/ws/start") as ws:
        data = ws.receive_json()
        assert data == {
            "type": "dos_status",
            "running": True,
            "packets_sent": 10,
            "errors": 0,
            "last_error": None,
            "ts": 1700000000,
        }

    mock_service.start.assert_awaited_once()
    mock_service.stop.assert_awaited_once()


def test_ws_start_rejected_when_device_dependency_fails(mock_service):
    app = FastAPI()
    app.include_router(dos_attack_router)

    def fail_dep():
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION)

    app.dependency_overrides[get_monitor_device_ws] = fail_dep
    app.dependency_overrides[get_dos_attack_service] = lambda: mock_service
    client = TestClient(app)

    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/dos_attack/ws/start"):
            pass

    assert exc_info.value.code == status.WS_1008_POLICY_VIOLATION


    mock_service.start.assert_not_awaited()
    mock_service.stop.assert_not_awaited()


def test_post_stop_stops_service(client, mock_service):
    response = client.post("/dos_attack/stop")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "message": "dos attack was stopped",
    }
    mock_service.stop.assert_awaited_once()
