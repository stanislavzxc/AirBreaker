import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from models.enums import DeauthType
from services.handshake import HandshakeService


@pytest.fixture
def service():
    return HandshakeService()


@pytest.fixture
def mock_deps(mocker):
    mock_network = SimpleNamespace(
        bssid="AA:BB:CC:DD:EE:FF",
        ssid="TestWiFi",
        channel=6,
        clients_mac=["11:22:33:44:55:66", "77:88:99:AA:BB:CC"]
    )
    mocker.patch("services.handshake.app_state", SimpleNamespace(current_network=mock_network))

    mock_run_cmd = mocker.patch("services.handshake.run_command", new_callable=AsyncMock, return_value=(0, "", ""))
    mock_clear = mocker.patch("services.handshake.wifi_packets_clear")
    
    mocker.patch("asyncio.sleep", new_callable=AsyncMock)

    mock_sniffer_instance = MagicMock()
    mock_sniffer_instance.running = True
    mock_sniffer_cls = mocker.patch("services.handshake.AsyncSniffer", return_value=mock_sniffer_instance)

    mock_builder_instance = MagicMock()
    mock_builder_instance.kill_all_users = AsyncMock()
    mock_builder_instance.kill_many_users = AsyncMock()
    mock_builder_instance.kill_one_user = AsyncMock()
    mock_builder_cls = mocker.patch("services.handshake.PacketsBuilder", return_value=mock_builder_instance)

    return SimpleNamespace(
        network=mock_network,
        run_cmd=mock_run_cmd,
        clear=mock_clear,
        sniffer_cls=mock_sniffer_cls,
        sniffer=mock_sniffer_instance,
        builder_cls=mock_builder_cls,
        builder=mock_builder_instance,
    )


async def test_start_capture_already_running(service, mock_deps):
    service._sniffer = MagicMock(running=True)

    await service.start_capture("wlan0mon", DeauthType.ALL)

    mock_deps.clear.assert_not_called()
    mock_deps.run_cmd.assert_not_called()
    mock_deps.sniffer_cls.assert_not_called()


async def test_start_capture_deauth_all(service, mock_deps):
    await service.start_capture("wlan0mon", DeauthType.ALL)

    mock_deps.clear.assert_called_once()
    mock_deps.run_cmd.assert_awaited_once_with("iw", "dev", "wlan0mon", "set", "channel", "6")
    mock_deps.sniffer.start.assert_called_once()

    assert service.deauth_task is not None
    await service.deauth_task
    mock_deps.builder.kill_all_users.assert_awaited_once()


@pytest.mark.asyncio
async def test_start_capture_deauth_many(service, mock_deps):
    await service.start_capture("wlan0mon", DeauthType.MANY)

    assert service.deauth_task is not None
    await service.deauth_task
    mock_deps.builder.kill_many_users.assert_awaited_once_with(mock_deps.network.clients_mac)


@pytest.mark.asyncio
async def test_start_capture_deauth_one(service, mock_deps):
    mock_deps.network.clients_mac = ["11:22:33:44:55:66"]

    await service.start_capture("wlan0mon", DeauthType.ONE)

    assert service.deauth_task is not None
    await service.deauth_task
    mock_deps.builder.kill_one_user.assert_awaited_once_with("11:22:33:44:55:66")


@pytest.mark.asyncio
async def test_stop_capture(service):
    async def dummy_attack():
        await asyncio.sleep(10)

    service.deauth_task = asyncio.create_task(dummy_attack())
    
    mock_sniffer = MagicMock(running=True)
    service._sniffer = mock_sniffer

    await service.stop_capture()

    assert service.deauth_task is None
    mock_sniffer.stop.assert_called_once()
    assert service._sniffer is None


@pytest.mark.asyncio
async def test_stream_results(service, mocker):
    mock_model_cls = mocker.patch("services.handshake.HandshakeModel", side_effect=lambda **kwargs: kwargs)

    valid_payload = {"type": "handshake", "bssid": "AA:BB:CC:DD:EE:FF", "packet": b"raw_bytes"}
    ignored_payload = {"type": "network_update", "data": "some_info"}

    await service.queue.put(ignored_payload)
    await service.queue.put(valid_payload)

    stream = service.stream_results()
    result = await asyncio.wait_for(anext(stream), timeout=1.0)

    assert result == valid_payload
    mock_model_cls.assert_called_once_with(**valid_payload)
    assert service.queue.empty()
