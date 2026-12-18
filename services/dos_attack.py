# SPDX-License-Identifier: GPL-3.0-or-later

import asyncio
import time
from asyncio import Task

from models import DosAttackModel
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

        self.packets_sent = 0
        self.errors = 0
        self.last_error: str | None = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                await self._pkt.kill_all_users()
                self.packets_sent += 1
            except Exception as e:
                self.errors += 1
                self.last_error = str(e)

    async def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self.packets_sent = 0
        self.errors = 0
        self.last_error = None
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            await self._task
            self._task = None

    async def stream_results(self, interval: float = 0.2):
        while True:
            yield DosAttackModel(
                type="dos_status",
                running=self.is_running,
                packets_sent=self.packets_sent,
                errors=self.errors,
                last_error=self.last_error,
                ts=int(time.time()),
            )
            await asyncio.sleep(interval)
