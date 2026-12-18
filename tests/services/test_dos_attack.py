import asyncio
from types import SimpleNamespace
import pytest
from services.dos_attack import DosAttackService


@pytest.fixture
def mock_deps(mocker):
    fake_state = SimpleNamespace(
        current_card="wlan0mon",
        current_network=SimpleNamespace(
            bssid="AA:BB:CC:DD:EE:FF",
            ssid="TestNet",
        ),
    )
    mocker.patch("services.dos_attack.app_state", fake_state)

    mock_builder_cls = mocker.patch("services.dos_attack.PacketsBuilder")
    mock_builder_instance = mock_builder_cls.return_value

    async def fake_kill():
        await asyncio.sleep(0)

    mock_builder_instance.kill_all_users = mocker.AsyncMock(
        side_effect=fake_kill
    )
    return fake_state, mock_builder_cls, mock_builder_instance


def test_init_reads_app_state(mock_deps):
    _, mock_builder_cls, _ = mock_deps

    service = DosAttackService()

    assert service.device == "wlan0mon"
    assert service.bssid == "AA:BB:CC:DD:EE:FF"
    assert service.ssid == "TestNet"
    assert service.is_running is False
    mock_builder_cls.assert_called_once_with(
        device="wlan0mon",
        bssid="AA:BB:CC:DD:EE:FF",
        ssid="TestNet",
    )


async def test_start_and_stop_lifecycle(mock_deps):
    _, _, mock_pkt = mock_deps
    service = DosAttackService()

    await service.start()
    assert service.is_running is True

    await asyncio.sleep(0.01)
    assert mock_pkt.kill_all_users.await_count >= 1

    await service.stop()
    assert service.is_running is False
    assert service._task is None


async def test_start_is_idempotent(mock_deps):
    service = DosAttackService()

    await service.start()
    first_task = service._task

    await service.start()
    assert service._task is first_task

    await service.stop()


async def test_restart_after_stop(mock_deps):
    _, _, mock_pkt = mock_deps
    service = DosAttackService()

    await service.start()
    await asyncio.sleep(0.01)
    await service.stop()

    first_count = mock_pkt.kill_all_users.await_count

    await service.start()
    assert service.is_running is True
    await asyncio.sleep(0.01)
    await service.stop()

    assert mock_pkt.kill_all_users.await_count > first_count


async def test_stop_when_not_started(mock_deps):
    service = DosAttackService()

    await service.stop()
    assert service.is_running is False
