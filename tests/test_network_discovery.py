import unittest
from unittest.mock import patch
from elink import DiscoveredPeer
import network

class DiscoveryTests(unittest.TestCase):
    @patch("network.discover_mdns")
    @patch("elink.discover_peers")
    @patch("network.get_status")
    def test_native_and_fallback(self, http, native, mdns):
        native.return_value=[DiscoveredPeer("ESP-a","192.168.1.2",15000),
                             DiscoveredPeer("ECS","192.168.1.3",15000)]
        mdns.return_value=[network.Device("Legacy","legacy","192.168.1.4")]
        http.side_effect=lambda ip: network.Device("Bar","bar",ip,"ESP32","0.4.0",elink_id="ESP-a") if ip.endswith(".2") else None
        result=network.discover(search_port=25001)
        native.assert_called_once_with(25001,6.0)
        self.assertEqual(len(result.devices),3)
        by_id={d.elink_id:d for d in result.devices}
        self.assertTrue(by_id["ESP-a"].web_available)
        self.assertFalse(by_id["ECS"].web_available)
        self.assertFalse(result.warnings)

    @patch("network.discover_mdns",return_value=[])
    @patch("elink.discover_peers",side_effect=OSError("port blocked"))
    def test_warning(self, native, mdns):
        r=network.discover(25001)
        self.assertIn("25001",r.warnings[0])
        self.assertEqual(r.devices,[])

    @patch("network.discover_mdns",return_value=[])
    @patch("elink.discover_peers")
    @patch("network.get_status")
    def test_duplicate_id_and_same_ip(self,http,native,mdns):
        native.return_value=[DiscoveredPeer("ESP","192.168.1.2",15000),
                             DiscoveredPeer("ESP","192.168.1.2",15001),
                             DiscoveredPeer("Different","192.168.1.2",15002)]
        http.return_value=network.Device("Bar","bar","192.168.1.2",elink_id="ESP")
        r=network.discover()
        self.assertEqual(len({d.key for d in r.devices}),3)
        self.assertFalse(next(d for d in r.devices if d.elink_id=="Different").web_available)
