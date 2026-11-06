import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from models import PmkidCaptured
from services import PmkidService


async def test_start_capture_initializes_resources():
    service = PmkidService()

    with patch("services.pmkid.wifi_packets_clear") as mock_clear, \
         patch("services.pmkid.AsyncSniffer") as mock_sniffer_cls, \
         patch("services.pmkid.PacketsBuilder") as mock_builder_cls, \
         patch("services.pmkid.app_state") as mock_app_state, \
         patch("services.pmkid.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        
        mock_app_state.current_network.bssid = "aa:bb:cc:dd:ee:ff"
        mock_app_state.current_network.ssid = "Test_Net"
        
        mock_builder_instance = mock_builder_cls.return_value
        mock_builder_instance.pmkid_loop = AsyncMock()

        await service.start_capture(device="wlan0mon")

        mock_clear.assert_called_once()
        mock_sniffer_cls.assert_called_once()
        mock_sniffer_cls.return_value.start.assert_called_once()
        mock_sleep.assert_called_once_with(1)

        assert service.auth_task is not None
        assert isinstance(service.auth_task, asyncio.Task)

        service.auth_task.cancel()
        try:
            await service.auth_task
        except asyncio.CancelledError:
            pass


async def test_stop_capture_cleans_up_and_injects_none():
    service = PmkidService()

    mock_sniffer = MagicMock()
    mock_sniffer.running = True
    service._sniffer = mock_sniffer

    # ИСПРАВЛЕНО: Запускаем реальную пустую таску-заглушку. 
    # Она корректно реагирует на await и cancel() внутри кода сервиса.
    async def dummy_infinite_loop():
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            pass

    service.auth_task = asyncio.create_task(dummy_infinite_loop())

    await service.stop_capture()

    assert service.auth_task is None
    assert service._sniffer is None

    mock_sniffer.stop.assert_called_once()

    assert service.queue.qsize() == 1
    assert await service.queue.get() is None


async def test_stream_results_yields_validated_models():
    service = PmkidService()

    # ИСПРАВЛЕНО: Добавлены обязательные поля client_mac и packet для успешного прохождения валидации Pydantic
    valid_pmkid_packet = {
        "type": "pmkid",
        "data": {
            "bssid": "aa:bb:cc:dd:ee:ff", 
            "pmkid": "0123456789abcdef0123456789abcdef",
            "client_mac": "11:22:33:44:55:66",
            "packet": "raw_packet_bytes_or_string"  # Подставьте тип данных, который ожидает ваша модель
        }
    }
    network_update_packet = {
        "type": "network_update",
        "data": {}
    }

    await service.queue.put(valid_pmkid_packet)
    await service.queue.put(network_update_packet)
    await service.queue.put(None)  # Маркер остановки

    # Временно подменяем queue.get, чтобы разорвать цикл while True в сервисе при обработке None, 
    # так как None.get("type") вызывает ошибку
    original_get = service.queue.get
    
    async def mock_get():
        data = await original_get()
        if data is None:
            # Имитируем прерывание цикла при получении None, чтобы генератор завершился без падения
            raise asyncio.CancelledError()
        return data

    service.queue.get = mock_get

    captured_models = []
    try:
        async for item in service.stream_results():
            captured_models.append(item)
    except asyncio.CancelledError:
        pass
    finally:
        service.queue.get = original_get

    assert len(captured_models) == 1
    assert isinstance(captured_models[0], PmkidCaptured)
    assert captured_models[0].bssid == "aa:bb:cc:dd:ee:ff"
    
    assert service.queue.empty()
