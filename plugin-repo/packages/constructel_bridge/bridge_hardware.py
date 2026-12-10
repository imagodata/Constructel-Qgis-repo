"""Détection locale RAM physique / CPU, sans commande ni dépendance externe."""
from __future__ import annotations

import ctypes
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Hardware:
    ram_bytes: Optional[int]
    cpu_count: Optional[int]
    memory_source: str


def _windows_memory_bytes():
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_uint32), ("dwMemoryLoad", ctypes.c_uint32),
                    ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                    ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                    ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                    ("ullAvailExtendedVirtual", ctypes.c_uint64)]

    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(status)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    function = kernel.GlobalMemoryStatusEx
    function.argtypes = [ctypes.POINTER(MemoryStatus)]
    function.restype = ctypes.c_int
    return int(status.ullTotalPhys) if function(ctypes.byref(status)) else None


def _positive(value):
    return value if isinstance(value, int) and value > 0 else None


def detect_hardware():
    """RAM totale stable ; la RAM libre n'influence pas la recommandation.

    Le nombre de CPU logiques est borné à l'affinité disponible lorsqu'elle
    existe. En cas d'échec, la valeur reste inconnue, jamais inventée.
    """
    ram, source = None, "unknown"
    if sys.platform == "win32":
        try:
            ram = _positive(_windows_memory_bytes())
            source = "windows" if ram else "unknown"
        except (AttributeError, OSError, ValueError):
            pass
    else:
        try:
            pages = _positive(os.sysconf("SC_PHYS_PAGES"))
            size = _positive(os.sysconf("SC_PAGE_SIZE"))
            ram = pages * size if pages and size else None
            source = "sysconf" if ram else "unknown"
        except (AttributeError, OSError, ValueError):
            pass
        if ram is None and sys.platform.startswith("linux"):
            try:
                for line in Path("/proc/meminfo").read_text().splitlines():
                    fields = line.split()
                    if fields and fields[0] == "MemTotal:" and len(fields) == 3 and fields[2] == "kB":
                        ram = _positive(int(fields[1]) * 1024)
                        source = "proc" if ram else "unknown"
                        break
            except (OSError, ValueError):
                pass
    try:
        cpus = _positive(os.cpu_count())
    except (OSError, NotImplementedError):
        cpus = None
    try:
        allowed = _positive(len(os.sched_getaffinity(0)))
        cpus = min(cpus, allowed) if cpus and allowed else cpus or allowed
    except (AttributeError, OSError, NotImplementedError):
        pass
    return Hardware(ram, cpus, source)


def recommended_profile(hardware):
    if hardware.ram_bytes is None or hardware.ram_bytes <= 10 * 1024**3:
        return "light"
    if hardware.ram_bytes <= 20 * 1024**3:
        return "balanced"
    return "comfort"


def profile_targets(profile, hardware):
    if profile not in ("light", "balanced", "comfort"):
        raise ValueError("Unknown performance profile")
    cache, threads = {"light": (1000, 2), "balanced": (5000, 4), "comfort": (10000, 8)}[profile]
    # QGIS impose au moins 2 threads pour éviter des blocages Qt. Sur un CPU
    # unique, QGIS normalise lui-même à son nombre de threads disponibles.
    threads = max(2, min(threads, hardware.cpu_count or 2))
    return cache, threads
