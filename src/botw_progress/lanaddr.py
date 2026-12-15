"""Which of this PC's addresses a phone on the same network can open.

The system's outgoing address is not enough: a VPN that carries all traffic makes that its own address, which no
phone on the local network can reach. So the network adapters are compared instead, and the outgoing address only
decides between equally good ones, or is the fallback where the adapters can't be read (macOS).
"""

import ipaddress
import socket
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from .winadapters import ETHERNET_TYPES, hardware_interface, ipv4_adapters

SYS_NET = Path('/sys/class/net')
ROUTES = Path('/proc/net/route')
LINUX_ETHERNET = '1'  # ARPHRD_ETHER, Wi-Fi too; WireGuard and tun have 65534, PPP 512
SIOCGIFADDR = 0x8915


class Adapter(NamedTuple):
    ip: str
    ethernet: bool  # Ethernet or Wi-Fi, not a tunnel (WireGuard, tun, Tailscale, PPP)
    gateway: bool  # has a router
    hardware: bool  # a real network card, not a bridge, virtual switch or TAP device


def reachable(ip):
    address = ipaddress.ip_address(ip)
    return not (address.is_loopback or address.is_link_local or address.is_unspecified)


def pick(adapters, preferred):
    """The address to open on the phone, or None if every adapter is a tunnel. `preferred` wins between equals."""
    usable = [a for a in adapters if a.ethernet and reachable(a.ip)]
    best = max(usable, key=lambda a: (a.gateway, a.hardware, a.ip == preferred), default=None)
    return best.ip if best else None


def interface_address(name):
    """The IPv4 address of a Linux network interface, or None."""
    import fcntl

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            reply = fcntl.ioctl(s.fileno(), SIOCGIFADDR, name.encode()[:15].ljust(256, b'\0'))
        except OSError:
            return None
    return socket.inet_ntoa(reply[20:24])


def default_route_interfaces(routes: Path):
    """Interfaces with a router in the main routing table. WireGuard VPNs use a table of their own, so the local
    network keeps its router here while one is connected."""
    rows = [line.split() for line in routes.read_text().splitlines()[1:]]
    return {row[0] for row in rows if row[1] == row[7] == '00000000' and row[2] != '00000000'}


def linux_adapters(
    net: Path = SYS_NET, routes: Path = ROUTES, address_of: Callable[[str], str | None] = interface_address
):
    with_router = default_route_interfaces(routes)
    found = []
    for folder in sorted(net.iterdir()):
        # bonding_masters is a plain file in this folder
        if not folder.is_dir() or (folder / 'operstate').read_text().strip() == 'down':
            continue
        ip = address_of(folder.name)
        if ip:
            ethernet = (folder / 'type').read_text().strip() == LINUX_ETHERNET
            found.append(Adapter(ip, ethernet, folder.name in with_router, (folder / 'device').exists()))
    return found


def windows_adapters():
    return [
        Adapter(a.ip, a.kind in ETHERNET_TYPES, a.gateway != '0.0.0.0', hardware_interface(a.index))
        for a in ipv4_adapters()
    ]


def read_adapters():
    """This PC's adapters, or none where they can't be read."""
    try:
        if sys.platform == 'win32':
            return windows_adapters()
        if sys.platform == 'linux':
            return linux_adapters()
    except OSError:
        pass
    return []


def outgoing_address():
    """The address this PC's traffic leaves from (a VPN's, while one carries it all), or None."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(('10.255.255.255', 1))  # UDP: picks the outgoing interface, sends nothing
        except OSError:
            return None
        return s.getsockname()[0]


def lan_address(current=None):
    """This PC's address on the local network, or None. `current`, the one in use, is kept while it is as good as
    any other."""
    outgoing = outgoing_address()
    ip = pick(read_adapters(), current or outgoing) or outgoing
    return ip if ip and reachable(ip) else None
