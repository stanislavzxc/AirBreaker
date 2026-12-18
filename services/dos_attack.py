import asyncio
from asyncio import Task

from state import app_state
from utils.network import PacketsBuilder


class DosAttackService:
    def __init__(self):
        self.device: str = app_state.current_card
        self.bssid: str = app_state.current_network.bssid
        self.ssid: str = app_state.current_network.ssid

        self._pkt = PacketsBuilder(
            device=self.device,
            bssid=self.bssid,
            ssid=self.ssid,
        )

        self._stop_event = asyncio.Event()
        self._task: Task | None = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            await self._pkt.kill_all_users()

    async def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            await self._task
            self._task = None
