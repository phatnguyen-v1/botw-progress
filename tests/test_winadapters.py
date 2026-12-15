import ctypes
from types import SimpleNamespace

import pytest

from botw_progress import lanaddr, winadapters
from botw_progress.winadapters import IfRow2, IpAdapterInfo, IpAddrString

CARD, TUNNEL = 17, 7  # made-up interface indexes


class FakeIpHelper:
    """iphlpapi.dll with a network card and a VPN tunnel, or one that answers with an error."""

    def __init__(self, *results):
        self.results = list(results)
        self.entries = (IpAdapterInfo * 2)(
            IpAdapterInfo(
                index=CARD, type=6, addresses=IpAddrString(ip=b'192.168.1.22'), gateways=IpAddrString(ip=b'192.168.1.1')
            ),
            IpAdapterInfo(
                index=TUNNEL, type=53, addresses=IpAddrString(ip=b'10.64.0.5'), gateways=IpAddrString(ip=b'0.0.0.0')
            ),
        )
        self.entries[0].next = ctypes.addressof(self.entries[1])

    def GetAdaptersInfo(self, buffer, _size):
        result = self.results.pop(0)
        if result == winadapters.NO_ERROR:
            ctypes.memmove(buffer, self.entries, ctypes.sizeof(self.entries))
        return result

    def GetIfEntry2(self, pointer):
        row = pointer._obj
        row.flags = winadapters.HARDWARE_INTERFACE if row.index == CARD else 0
        return winadapters.NO_ERROR if row.index in (CARD, TUNNEL) else 2


@pytest.fixture
def use_windows(monkeypatch):
    def use(*results):
        monkeypatch.setattr(ctypes, 'windll', SimpleNamespace(iphlpapi=FakeIpHelper(*results)), raising=False)

    return use


def test_the_row_is_as_large_as_windows_expects():
    assert ctypes.sizeof(IfRow2) == winadapters.IF_ROW2_SIZE


@pytest.mark.parametrize('results', [[0], [winadapters.ERROR_BUFFER_OVERFLOW, 0]])
def test_windows_adapters(use_windows, results):
    use_windows(*results)

    assert lanaddr.windows_adapters() == [
        lanaddr.Adapter('192.168.1.22', ethernet=True, gateway=True, hardware=True),
        lanaddr.Adapter('10.64.0.5', ethernet=False, gateway=False, hardware=False),
    ]


def test_no_adapters(use_windows):
    use_windows(winadapters.ERROR_NO_DATA)

    assert winadapters.ipv4_adapters() == []


def test_a_failed_call_is_an_os_error(use_windows):
    use_windows(5)

    with pytest.raises(OSError, match='GetAdaptersInfo failed: 5'):
        winadapters.ipv4_adapters()


def test_an_unknown_interface_is_no_hardware(use_windows):
    use_windows()

    assert not winadapters.hardware_interface(99)
