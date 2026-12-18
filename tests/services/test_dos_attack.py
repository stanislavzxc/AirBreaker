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
    assert service.packets_sent == 0
    assert service.errors == 0
    assert service.last_error is None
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
    assert service.packets_sent >= 1
    assert service.errors == 0
    assert service.last_error is None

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


async def test_restart_resets_counters(mock_deps):
    _, _, mock_pkt = mock_deps
    service = DosAttackService()

    await service.start()
    await asyncio.sleep(0.01)
    await service.stop()

    assert service.packets_sent > 0

    service.errors = 3
    service.last_error = "prev error"

    async def single_kill():
        await asyncio.sleep(0.05)

    mock_pkt.kill_all_users.side_effect = single_kill

    await service.start()
    assert service.packets_sent == 0
    assert service.errors == 0
    assert service.last_error is None
    await service.stop()


async def test_stop_when_not_started(mock_deps):
    service = DosAttackService()

    await service.stop()
    assert service.is_running is False


async def test_loop_handles_exceptions(mock_deps):
    _, _, mock_pkt = mock_deps

    async def fail_kill():
        await asyncio.sleep(0)
        raise RuntimeError("tx failed")

    mock_pkt.kill_all_users.side_effect = fail_kill
    service = DosAttackService()

    await service.start()
    await asyncio.sleep(0.01)
    await service.stop()

    assert service.packets_sent == 0
    assert service.errors >= 1
    assert service.last_error == "tx failed"


async def test_stream_results_yields_model(mock_deps, mocker):
    mocker.patch("services.dos_attack.time.time", return_value=1234.9)
    service = DosAttackService()
    service.packets_sent = 5
    service.errors = 1
    service.last_error = "err"

    gen = service.stream_results(interval=0.001)
    first = await anext(gen)
    second = await anext(gen)
    await gen.aclose()

    assert first.type == "dos_status"
    assert first.running is False
    assert first.packets_sent == 5
    assert first.errors == 1
    assert first.last_error == "err"
    assert first.ts == 1234
    assert isinstance(first.ts, int)
    assert second.type == "dos_status"
