# test_pmkid.py
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from scapy.layers.dot11 import Dot11AssoReq, Dot11Elt

from utils.network import PacketsBuilder


async def test_packets_builder_asso_request_structure():
    builder = PacketsBuilder(
        bssid="aa:bb:cc:dd:ee:ff", 
        device="wlan0mon", 
        ssid="Test_WiFi"
    )
    test_mac = "11:22:33:44:55:66"

    with patch("utils.network.packets_builder.sendp") as mock_sendp:
        await builder.asso_request(random_mac=test_mac)
        
        mock_sendp.assert_called_once()
        
        packet = mock_sendp.call_args[0][0]
        
        assert packet.addr1 == "aa:bb:cc:dd:ee:ff" 
        assert packet.addr2 == test_mac           
        
        assert packet.haslayer(Dot11AssoReq)
        assert packet[Dot11Elt].info == b"Test_WiFi"
