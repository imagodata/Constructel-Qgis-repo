"""Sonde Windows réelle simulée au niveau ctypes, paliers et inconnus explicites."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from constructel_bridge import bridge_hardware as hardware


@pytest.mark.parametrize("ram,expected", [(8, "light"), (16, "balanced"), (32, "comfort"), (7.7, "light")])
def test_windows_memory_status_ex_and_recommendation(monkeypatch, ram, expected):
    class Function:
        def __call__(self, pointer):
            assert pointer._obj.dwLength == hardware.ctypes.sizeof(pointer._obj)
            pointer._obj.ullTotalPhys = int(ram*1024**3)
            pointer._obj.ullAvailPhys = 1024  # Ne doit pas faire varier le profil selon la mémoire libre.
            return 1

    monkeypatch.setattr(hardware.sys, "platform", "win32")
    monkeypatch.setattr(hardware.ctypes, "WinDLL", lambda *a, **k: SimpleNamespace(GlobalMemoryStatusEx=Function()), raising=False)
    monkeypatch.setattr(hardware.os, "cpu_count", lambda: 8)
    monkeypatch.setattr(hardware.os, "sched_getaffinity", lambda pid: set(range(4)), raising=False)
    result = hardware.detect_hardware()
    assert result.ram_bytes == int(ram*1024**3) and result.cpu_count == 4
    assert result.memory_source == "windows"
    assert hardware.recommended_profile(result) == expected


def test_windows_api_failure_preserves_unknown_memory_and_cautious_recommendation(monkeypatch):
    monkeypatch.setattr(hardware.sys, "platform", "win32")

    def fail(*args, **kwargs):
        raise OSError("not available")

    monkeypatch.setattr(hardware.ctypes, "WinDLL", fail, raising=False)
    monkeypatch.setattr(hardware.os, "cpu_count", lambda: None)
    monkeypatch.setattr(hardware.os, "sched_getaffinity", fail, raising=False)
    result = hardware.detect_hardware()
    assert result == hardware.Hardware(None, None, "unknown")
    assert hardware.recommended_profile(result) == "light"
    assert hardware.profile_targets("light", result) == (1000, 2)


def test_linux_sysconf_and_cpu_affinity(monkeypatch):
    monkeypatch.setattr(hardware.sys, "platform", "linux")
    monkeypatch.setattr(hardware.os, "sysconf", lambda key: {"SC_PHYS_PAGES": 16*1024**3//4096, "SC_PAGE_SIZE": 4096}[key])
    monkeypatch.setattr(hardware.os, "cpu_count", lambda: 16)
    monkeypatch.setattr(hardware.os, "sched_getaffinity", lambda pid: {0, 1}, raising=False)
    result = hardware.detect_hardware()
    assert result == hardware.Hardware(16*1024**3, 2, "sysconf")
    assert hardware.profile_targets(hardware.recommended_profile(result), result) == (5000, 2)


def test_linux_proc_fallback_and_invalid_zero_memory(monkeypatch):
    monkeypatch.setattr(hardware.sys, "platform", "linux")
    monkeypatch.setattr(hardware.os, "sysconf", lambda key: -1)
    monkeypatch.setattr(hardware.Path, "read_text", lambda self: "MemTotal:       33554432 kB\nMemFree: 1 kB\n")
    assert hardware.detect_hardware().ram_bytes == 32*1024**3
    monkeypatch.setattr(hardware.Path, "read_text", lambda self: "MemTotal: 0 kB\n")
    assert hardware.detect_hardware().ram_bytes is None


@pytest.mark.parametrize("cpus,target", [(1, 2), (2, 2), (4, 4), (16, 8), (None, 2)])
def test_threads_are_capped_by_cpu_with_qgis_minimum(cpus, target):
    assert hardware.profile_targets("comfort", hardware.Hardware(32*1024**3, cpus, "test")) == (10000, target)
