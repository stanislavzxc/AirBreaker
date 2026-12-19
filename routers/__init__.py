# SPDX-License-Identifier: GPL-3.0-or-later
from .rest.choose_network import current_network_router
from .rest.monitor_mode import monitor_router
from .rest.network_cards import network_card_router
from .ws.dos_attack import dos_attack_router
from .ws.handshake import handshake_router
from .ws.pmkid import pmkid_router
from .ws.wifi_scanning import scanning_router
