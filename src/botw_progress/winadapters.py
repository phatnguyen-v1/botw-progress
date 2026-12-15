"""Windows' network adapters, from the IP Helper API (iphlpapi.dll)."""

import ctypes
from typing import NamedTuple

ETHERNET_TYPES = (6, 71)  # IF_TYPE_ETHERNET_CSMACD, IF_TYPE_IEEE80211; VPN tunnels are 53, 131 or 23 (PPP)
NO_ERROR = 0
ERROR_BUFFER_OVERFLOW = 111
ERROR_NO_DATA = 232
IF_ROW2_SIZE = 1352
HARDWARE_INTERFACE = 1  # the first bit of MIB_IF_ROW2.InterfaceAndOperStatusFlags


class WindowsAdapter(NamedTuple):
    index: int
    kind: int
    ip: str
    gateway: str


class IpAddrString(ctypes.Structure):
    _fields_ = (
        ('next', ctypes.c_void_p),
        ('ip', ctypes.c_char * 16),
        ('mask', ctypes.c_char * 16),
        ('context', ctypes.c_uint32),
    )


class IpAdapterInfo(ctypes.Structure):
    """IP_ADAPTER_INFO, up to the last field read here (the entries are linked, so its full size doesn't matter)."""

    _fields_ = (
        ('next', ctypes.c_void_p),
        ('combo_index', ctypes.c_uint32),
        ('name', ctypes.c_char * 260),
        ('description', ctypes.c_char * 132),
        ('address_length', ctypes.c_uint32),
        ('address', ctypes.c_ubyte * 8),
        ('index', ctypes.c_uint32),
        ('type', ctypes.c_uint32),
        ('dhcp_enabled', ctypes.c_uint32),
        ('current_address', ctypes.c_void_p),
        ('addresses', IpAddrString),
        ('gateways', IpAddrString),
    )


class IfRow2(ctypes.Structure):
    """MIB_IF_ROW2, up to the flags; the rest is padding to its full size."""

    _fields_ = (
        ('luid', ctypes.c_uint64),
        ('index', ctypes.c_uint32),
        ('guid', ctypes.c_ubyte * 16),
        ('alias', ctypes.c_uint16 * 257),
        ('description', ctypes.c_uint16 * 257),
        ('address_length', ctypes.c_uint32),
        ('address', ctypes.c_ubyte * 32),
        ('permanent_address', ctypes.c_ubyte * 32),
        ('mtu', ctypes.c_uint32),
        ('type', ctypes.c_uint32),
        ('tunnel_type', ctypes.c_uint32),
        ('media_type', ctypes.c_uint32),
        ('physical_medium', ctypes.c_uint32),
        ('access_type', ctypes.c_uint32),
        ('direction', ctypes.c_uint32),
        ('flags', ctypes.c_ubyte),
        ('rest', ctypes.c_ubyte * 199),
    )


def ipv4_adapters():
    """Every adapter with its first IPv4 address and router ('0.0.0.0': none)."""
    get = ctypes.windll.iphlpapi.GetAdaptersInfo
    size = ctypes.c_uint32(16 * 1024)
    buffer = ctypes.create_string_buffer(size.value)
    result = get(buffer, ctypes.byref(size))
    if result == ERROR_BUFFER_OVERFLOW:  # size is now what it needs
        buffer = ctypes.create_string_buffer(size.value)
        result = get(buffer, ctypes.byref(size))
    if result == ERROR_NO_DATA:
        return []
    if result != NO_ERROR:
        raise OSError(f'GetAdaptersInfo failed: {result}')
    found = []
    at = ctypes.addressof(buffer)
    while at:
        info = IpAdapterInfo.from_address(at)
        found.append(WindowsAdapter(info.index, info.type, info.addresses.ip.decode(), info.gateways.ip.decode()))
        at = info.next
    return found


def hardware_interface(index):
    """Is this a real network card? Virtual switches, TAP devices and VPN tunnels are not."""
    row = IfRow2()
    row.index = index
    if ctypes.windll.iphlpapi.GetIfEntry2(ctypes.byref(row)) != NO_ERROR:
        return False
    return bool(row.flags & HARDWARE_INTERFACE)
