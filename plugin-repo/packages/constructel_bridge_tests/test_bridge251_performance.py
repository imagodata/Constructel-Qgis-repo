"""Préférences explicites, réversibles et indépendantes de la connexion GIS."""
from __future__ import annotations

import copy
import json

import pytest
from constructel_bridge import bridge_performance as performance
from constructel_bridge.bridge_hardware import Hardware


class Settings:
    def __init__(self, values=None):
        self.values = dict(values or {})

    def value(self, key, default=None):
        return self.values.get(key, default)

    def contains(self, key):
        return key in self.values

    def setValue(self, key, value):
        self.values[key] = value

    def remove(self, key):
        self.values.pop(key, None)

    def sync(self):
        pass


class Application:
    def __init__(self, threads=8):
        self.threads = threads

    def maxThreads(self):
        return self.threads

    def setMaxThreads(self, value):
        self.threads = value


@pytest.fixture(autouse=True)
def project_helpers(monkeypatch):
    monkeypatch.setattr(performance, "detect_hardware", lambda: Hardware(8*1024**3, 8, "test"))
    monkeypatch.setattr(performance, "apply_low_memory_profile", lambda project, **kwargs: {"layers": 3})
    monkeypatch.setattr(performance, "restore_low_memory_profile", lambda project: {"layers": 3})


def test_persistent_snapshot_restores_presence_values_and_live_threads_exactly():
    original = {performance.TABLE_MODE: "ShowSelected", performance.TABLE_CACHE: 0,
                performance.MAX_THREADS: -1, "qgis/parallel_rendering": False,
                "qgis/enableMacros": "Never", "PostgreSQL/connections/example/authcfg": "private"}
    settings, app = Settings(original), Application(-1)
    performance.apply_profile(None, settings, app, operator_schemas=("wyre",))
    assert settings.value(performance.TABLE_MODE) == "ShowVisible"
    assert settings.value(performance.TABLE_CACHE) == 1000
    assert settings.value(performance.MAX_THREADS) == app.threads == 2
    assert settings.value("qgis/parallel_rendering") is False
    assert performance.has_settings_profile(settings)
    # Nouveau contrôleur / nouvelle instance de préférences, comme après redémarrage.
    reloaded = Settings(json.loads(json.dumps(settings.values)))
    performance.restore_profile(None, reloaded, app)
    assert reloaded.values == original
    assert app.threads == -1


def test_initially_absent_keys_are_removed_and_reapply_keeps_initial_snapshot():
    settings, app = Settings(), Application(6)
    performance.apply_profile(None, settings, app, operator_schemas=("wyre",))
    snapshot = settings.value(performance.SETTINGS_STATE)
    performance.apply_profile(None, settings, app, operator_schemas=("orange",))
    assert settings.value(performance.SETTINGS_STATE) == snapshot
    performance.restore_profile(None, settings, app)
    assert settings.values == {} and app.threads == 6


@pytest.mark.parametrize("before,after", [(300, 300), (1000, 1000), (10000, 1000), (0, 1000)])
def test_row_cache_cap_never_increases_existing_positive_limit(before, after):
    settings = Settings({performance.TABLE_CACHE: before})
    performance.apply_profile(None, settings, Application(), operator_schemas=("wyre",))
    assert settings.value(performance.TABLE_CACHE) == after


def test_editing_refusal_does_not_change_any_computer_setting(monkeypatch):
    settings, app = Settings({performance.TABLE_CACHE: 500}), Application()
    before = copy.deepcopy(settings.values)

    def refuse(*args, **kwargs):
        raise ValueError("editing")

    monkeypatch.setattr(performance, "apply_low_memory_profile", refuse)
    with pytest.raises(ValueError, match="editing"):
        performance.apply_profile(None, settings, app, operator_schemas=("wyre",))
    assert settings.values == before and app.threads == 8


def test_invalid_snapshot_refuses_before_changing_project_or_settings(monkeypatch):
    settings, app = Settings({performance.SETTINGS_STATE: '{"wrong":true}'}), Application()
    calls = []
    monkeypatch.setattr(performance, "apply_low_memory_profile", lambda *a, **k: calls.append(a))
    before = settings.values.copy()
    with pytest.raises(ValueError):
        performance.apply_profile(None, settings, app, operator_schemas=("wyre",))
    with pytest.raises(ValueError):
        performance.restore_profile(None, settings, app)
    assert not calls and settings.values == before and app.threads == 8


def test_invalid_project_snapshot_cannot_silently_remove_local_restore_point(monkeypatch):
    settings, app = Settings(), Application()
    performance.apply_profile(None, settings, app, operator_schemas=("wyre",))
    before = settings.values.copy()

    def refuse(*args):
        raise ValueError("bad project snapshot")

    monkeypatch.setattr(performance, "restore_low_memory_profile", refuse)
    with pytest.raises(ValueError):
        performance.restore_profile(None, settings, app)
    assert settings.values == before and app.threads == 2


@pytest.mark.parametrize("profile,ram,cpus,cache,threads", [
    (None, 8, 8, 1000, 2), (None, 16, 8, 5000, 4), (None, 32, 16, 10000, 8),
    (None, None, None, 1000, 2), ("light", 32, 16, 1000, 2),
    ("comfort", 8, 4, 10000, 4), ("balanced", 16, 2, 5000, 2),
])
def test_recommended_and_manual_profiles(profile, ram, cpus, cache, threads):
    settings, app = Settings(), Application(-1)
    hardware = Hardware(ram*1024**3 if ram else None, cpus, "test")
    performance.apply_profile(None, settings, app, operator_schemas=("wyre",),
                              profile=profile, hardware=hardware)
    assert settings.value(performance.TABLE_CACHE) == cache
    assert app.threads == threads


def test_switch_tiers_distinguishes_owned_caps_and_manual_lower_limits():
    settings, app = Settings(), Application(8)
    hardware = Hardware(32*1024**3, 16, "test")
    performance.apply_profile(None, settings, app, operator_schemas=(), profile="light", hardware=hardware)
    performance.apply_profile(None, settings, app, operator_schemas=(), profile="balanced", hardware=hardware)
    assert settings.value(performance.TABLE_CACHE) == 5000 and app.threads == 4
    settings.setValue(performance.TABLE_CACHE, 300)
    settings.setValue(performance.MAX_THREADS, 2)
    app.setMaxThreads(2)
    performance.apply_profile(None, settings, app, operator_schemas=(), profile="comfort", hardware=hardware)
    assert settings.value(performance.TABLE_CACHE) == 300 and app.threads == 2
    performance.restore_profile(None, settings, app)
    assert settings.values == {} and app.threads == 8


@pytest.mark.parametrize("stage", [performance.TABLE_MODE, performance.TABLE_CACHE,
                                    performance.MAX_THREADS, performance.SETTINGS_STATE, "sync", "threads"])
def test_partial_apply_failure_compensates_preferences_runtime_and_display(stage, monkeypatch):
    class FailingSettings(Settings):
        def setValue(self, key, value):
            if key == stage and not getattr(self, "failed", False):
                self.failed = True
                raise OSError("write failed")
            super().setValue(key, value)

        def sync(self):
            if stage == "sync" and not getattr(self, "failed", False):
                self.failed = True
                raise OSError("sync failed")

    class FailingApp(Application):
        def setMaxThreads(self, value):
            super().setMaxThreads(value)
            if stage == "threads" and not getattr(self, "failed", False):
                self.failed = True
                raise OSError("thread setting failed")

    display = {"value": "before"}
    monkeypatch.setattr(performance, "capture_display", lambda project: display["value"])
    monkeypatch.setattr(performance, "restore_display", lambda project, state: display.update(value=state))
    monkeypatch.setattr(performance, "apply_low_memory_profile",
                        lambda *a, **k: (display.update(value="changed") or {"layers": 1}))
    initial = {performance.TABLE_CACHE: 500, "unrelated": True}
    settings, app = FailingSettings(initial), FailingApp(8)
    with pytest.raises(OSError):
        performance.apply_profile(None, settings, app, operator_schemas=())
    assert settings.values == initial and app.threads == 8 and display["value"] == "before"


@pytest.mark.parametrize("stage", ["threads", "remove", "sync"])
def test_partial_restore_failure_keeps_applied_state_and_its_original_restore_point(stage, monkeypatch):
    class SettingsFailRestore(Settings):
        armed = False

        def remove(self, key):
            if self.armed and stage == "remove" and key == performance.SETTINGS_STATE:
                self.armed = False
                raise OSError("remove failed")
            super().remove(key)

        def sync(self):
            if self.armed and stage == "sync":
                self.armed = False
                raise OSError("sync failed")

    class AppFailRestore(Application):
        armed = False

        def setMaxThreads(self, value):
            super().setMaxThreads(value)
            if self.armed:
                self.armed = False
                raise OSError("threads failed")

    display = {"value": "applied"}
    monkeypatch.setattr(performance, "capture_display", lambda project: display["value"])
    monkeypatch.setattr(performance, "restore_display", lambda project, state: display.update(value=state))
    monkeypatch.setattr(performance, "restore_low_memory_profile",
                        lambda *args: (display.update(value="baseline") or {"layers": 1}))
    settings, app = SettingsFailRestore(), AppFailRestore(8)
    performance.apply_profile(None, settings, app, operator_schemas=())
    before = settings.values.copy()
    settings.armed = stage != "threads"
    app.armed = stage == "threads"
    with pytest.raises(OSError):
        performance.restore_profile(None, settings, app)
    assert settings.values == before and app.threads == 2 and display["value"] == "applied"
