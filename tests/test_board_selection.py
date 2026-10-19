from types import SimpleNamespace
import unittest
from tools.board_test import select_port


class BoardSelectionTests(unittest.TestCase):
    def port(self, name, mac):
        return SimpleNamespace(device=name, serial_number=mac)

    def test_only_dedicated_mac(self):
        ports = [self.port('COM17','68:EE:8F:60:77:38'),self.port('COM18','44:B1:76:A4:A9:44')]
        self.assertEqual(select_port(ports), 'COM18')

    def test_reject_missing_duplicate_and_protected_port(self):
        for ports in ([self.port('COM17','68:EE:8F:60:77:38')],
                      [self.port('COM18','44:B1:76:A4:A9:44'), self.port('COM19','44:B1:76:A4:A9:44')],
                      [self.port('COM17','44:B1:76:A4:A9:44')]):
            with self.subTest(ports=ports), self.assertRaises(RuntimeError):
                select_port(ports)
