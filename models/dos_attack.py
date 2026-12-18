# SPDX-License-Identifier: GPL-3.0-or-later

from pydantic import BaseModel


class DosAttackModel(BaseModel):
    type: str
    running: bool
    packets_sent: int
    errors: int
    last_error: str | None = None
    ts: int
