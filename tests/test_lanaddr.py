import sys

import pytest

from botw_progress import lanaddr
from botw_progress.lanaddr import Adapter, lan_address, linux_adapters, pick

LAN = Adapter('192.168.1.22', ethernet=True, gateway=True, hardware=True)
WIFI = Adapter('192.168.1.30', ethernet=True, gateway=True, hardware=True)
VPN = Adapter('10.64.0.5', ethernet=False, gateway=True, hardware=False)
TAP_VPN = Adapter('10.8.0.2', ethernet=True, gateway=True, hardware=False)
VIRTUAL_SWITCH = Adapter('172.23.112.1', ethernet=True, gateway=False, hardware=False)

ROUTE_HEADER = 'Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n'
DEFAULT_ROUTE = 'enp7s0\t00000000\t0101A8C0\t0003\t0\t0\t100\t00000000\t0\t0\t0\n'
LOCAL_ROUTE = 'docker0\t000011AC\t00000000\t0001\t0\t0\t0\t0000FFFF\t0\t0\t0\n'


def test_the_lan_address_wins_over_a_vpn_that_carries_the_traffic():
    assert pick([VPN, LAN], preferred=VPN.ip) == LAN.ip


def test_a_vpn_that_looks_like_ethernet_loses_to_the_real_adapter():
    assert pick([TAP_VPN, LAN], preferred=TAP_VPN.ip) == LAN.ip


def test_a_virtual_switch_loses_to_the_adapter_with_the_router():
    assert pick([VIRTUAL_SWITCH, LAN], preferred=None) == LAN.ip


def test_a_bridge_with_the_router_wins_over_a_cable_without_one():
    bridge = Adapter('192.168.1.40', ethernet=True, gateway=True, hardware=False)
    cable = Adapter('10.0.0.1', ethernet=True, gateway=False, hardware=True)

    assert pick([cable, bridge], preferred=None) == bridge.ip


@pytest.mark.parametrize('preferred', [LAN.ip, WIFI.ip])
def test_between_equal_adapters_the_preferred_one_is_kept(preferred):
    assert pick([LAN, WIFI], preferred) == preferred


@pytest.mark.parametrize('ip', ['127.0.0.1', '169.254.10.20', '0.0.0.0'])
def test_addresses_no_phone_can_open_are_left_out(ip):
    assert pick([Adapter(ip, ethernet=True, gateway=True, hardware=True)], preferred=ip) is None


def test_only_a_vpn_is_no_lan_address():
    assert pick([VPN], preferred=VPN.ip) is None


def add_interface(root, name, kind='1', state='up', hardware=False):
    folder = root / name
    folder.mkdir()
    (folder / 'type').write_text(f'{kind}\n')
    (folder / 'operstate').write_text(f'{state}\n')
    if hardware:
        (folder / 'device').mkdir()


def test_linux_adapters_with_mullvad_connected(tmp_path):
    net = tmp_path / 'net'
    net.mkdir()
    add_interface(net, 'enp7s0', hardware=True)
    add_interface(net, 'wg0-mullvad', kind='65534', state='unknown')
    add_interface(net, 'docker0')
    add_interface(net, 'wlan0', state='down', hardware=True)
    add_interface(net, 'enp8s0', hardware=True)
    (net / 'bonding_masters').write_text('')
    routes = tmp_path / 'route'
    routes.write_text(ROUTE_HEADER + DEFAULT_ROUTE + LOCAL_ROUTE)
    addresses = {
        'enp7s0': '192.168.1.22',
        'wg0-mullvad': '10.64.0.5',
        'docker0': '172.17.0.1',
        'wlan0': '192.168.1.30',
    }

    adapters = linux_adapters(net, routes, addresses.get)

    assert adapters == [
        Adapter('172.17.0.1', ethernet=True, gateway=False, hardware=False),
        LAN,
        Adapter('10.64.0.5', ethernet=False, gateway=False, hardware=False),
    ]
    assert pick(adapters, preferred='10.64.0.5') == '192.168.1.22'


@pytest.mark.skipif(sys.platform != 'linux', reason='asks Linux for its interfaces')
def test_linux_interface_addresses():
    assert lanaddr.interface_address('lo') == '127.0.0.1'
    assert lanaddr.interface_address('nosuchinterface') is None


def use_network(monkeypatch, adapters, outgoing):
    monkeypatch.setattr(lanaddr, 'read_adapters', lambda: adapters)
    monkeypatch.setattr(lanaddr, 'outgoing_address', lambda: outgoing)


def test_the_address_in_use_is_kept_when_a_vpn_connects(monkeypatch):
    use_network(monkeypatch, [LAN, WIFI, VPN], outgoing=VPN.ip)

    assert lan_address(current=WIFI.ip) == WIFI.ip


def test_without_an_address_in_use_the_outgoing_one_is_preferred(monkeypatch):
    use_network(monkeypatch, [LAN, WIFI], outgoing=WIFI.ip)

    assert lan_address() == WIFI.ip


def test_the_outgoing_address_is_the_fallback(monkeypatch):
    use_network(monkeypatch, [], outgoing='192.168.1.22')

    assert lan_address() == '192.168.1.22'


def test_no_network_is_no_address(monkeypatch):
    use_network(monkeypatch, [], outgoing='127.0.0.1')
    assert lan_address() is None
    use_network(monkeypatch, [], outgoing=None)
    assert lan_address() is None


def fail():
    raise OSError('no such file')


@pytest.mark.parametrize(
    ('platform', 'linux', 'windows', 'expected'),
    [
        ('linux', lambda: [LAN], fail, [LAN]),
        ('win32', fail, lambda: [WIFI], [WIFI]),
        ('darwin', fail, fail, []),
        ('linux', fail, fail, []),
    ],
)
def test_adapters_are_read_the_way_the_system_allows(monkeypatch, platform, linux, windows, expected):
    monkeypatch.setattr(lanaddr.sys, 'platform', platform)
    monkeypatch.setattr(lanaddr, 'linux_adapters', linux)
    monkeypatch.setattr(lanaddr, 'windows_adapters', windows)

    assert lanaddr.read_adapters() == expected


class FakeSocket:
    def __init__(self, error=None):
        self.error = error

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def connect(self, _address):
        if self.error:
            raise self.error

    def getsockname(self):
        return ('192.168.1.22', 50000)


@pytest.mark.parametrize(('error', 'expected'), [(None, '192.168.1.22'), (OSError('unreachable'), None)])
def test_outgoing_address(monkeypatch, error, expected):
    monkeypatch.setattr(lanaddr.socket, 'socket', lambda *_: FakeSocket(error))

    assert lanaddr.outgoing_address() == expected
