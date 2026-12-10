"""Profils adaptés au poste, explicites : préférences du poste et affichage du projet courant.

Les clés natives sont celles de QGIS 3.28–3.44. Aucune opération au chargement
du plugin : les préférences persistantes ne sont écrites que sur un clic.
"""
from __future__ import annotations

import json
from contextlib import contextmanager

from .bridge_hardware import detect_hardware, profile_targets, recommended_profile
from .bridge_performance_layers import (
    apply_low_memory_profile,
    capture_display,
    restore_display,
    restore_low_memory_profile,
)

SETTINGS_STATE = "constructel_bridge/performance/settings_v1"
TABLE_MODE = "qgis/attributeTableBehavior"
TABLE_CACHE = "qgis/attributeTableRowCache"
MAX_THREADS = "qgis/max_threads"
_KEYS = (TABLE_MODE, TABLE_CACHE, MAX_THREADS)


def _sync(settings):
    settings.sync()
    status = getattr(settings, "status", None)
    if status is not None and int(status()) != 0:
        raise OSError("QGIS settings could not be saved")


@contextmanager
def _change(project, settings, application):
    """Compensation sur exception : état immédiat, distinct du retour utilisateur."""
    before = {key: (settings.contains(key), settings.value(key, None)) for key in (*_KEYS, SETTINGS_STATE)}
    display = capture_display(project)
    threads = application.maxThreads()
    try:
        yield
    except Exception:
        # Toujours essayer les trois compensations, même si le disque de
        # préférences reste indisponible. Les instantanés initiaux sont gardés.
        failures = []
        try:
            for key, (present, value) in before.items():
                settings.setValue(key, value) if present else settings.remove(key)
            _sync(settings)
        except Exception as exc:
            failures.append(str(exc))
        try:
            application.setMaxThreads(threads)
        except Exception as exc:
            failures.append(str(exc))
        try:
            restore_display(project, display)
        except Exception as exc:
            failures.append(str(exc))
        if failures:
            raise RuntimeError("Performance change failed; rollback incomplete: " + "; ".join(failures))
        raise


def _integer(value, default):
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def _decode(raw):
    state = json.loads(raw)
    if (not isinstance(state, dict) or not {"values", "threads"} <= set(state)
            or set(state) - {"values", "threads", "applied", "profile"}):
        raise ValueError("Invalid performance settings snapshot")
    if not isinstance(state["threads"], int) or set(state["values"]) != set(_KEYS):
        raise ValueError("Invalid performance settings snapshot")
    for saved in state["values"].values():
        if (not isinstance(saved, dict) or set(saved) != {"present", "value"}
                or not isinstance(saved["present"], bool)
                or not isinstance(saved["value"], (str, int, float, bool, type(None)))):
            raise ValueError("Invalid performance settings snapshot")
    if "applied" in state and (not isinstance(state["applied"], dict)
            or set(state["applied"]) != {"cache", "threads", "threads_setting"}
            or not all(isinstance(value, int) for value in state["applied"].values())):
        raise ValueError("Invalid performance settings snapshot")
    if "profile" in state and state["profile"] not in ("light", "balanced", "comfort"):
        raise ValueError("Invalid performance settings snapshot")
    return state


def _snapshot(settings, application):
    raw = settings.value(SETTINGS_STATE, "")
    if raw:
        return _decode(raw)
    state = {"values": {}, "threads": application.maxThreads()}
    for key in _KEYS:
        value = settings.value(key, None)
        if not isinstance(value, (str, int, float, bool, type(None))):
            raise ValueError(f"Unsupported performance setting: {key}")
        state["values"][key] = {"present": settings.contains(key), "value": value}
    return state


def has_settings_profile(settings):
    return bool(settings.value(SETTINGS_STATE, ""))


def project_profile_count(project):
    # Même clé que le profil Farois manuel : un projet déjà préparé peut être
    # restauré depuis le Bridge, sans le paquet Python Farois sur Windows.
    return sum(bool(layer.customProperty("farois/low_memory/v1", ""))
               for layer in project.mapLayers().values())


def current_values(settings, application):
    return {
        "table_mode": str(settings.value(TABLE_MODE, "ShowAll")),
        "cache_rows": _integer(settings.value(TABLE_CACHE, 10000), 10000),
        "threads": application.maxThreads(),
    }


def _apply_profile(project, settings, application, *, operator_schemas, profile=None, hardware=None):
    """Activation explicite ; l'instantané initial survit aux réapplications.

    Le helper refuse toute couche ciblée en édition AVANT la première
    modification. Un instantané de préférences illisible refuse aussi avant
    toute modification. Les tables déjà ouvertes ne sont pas fermées.
    """
    state = _snapshot(settings, application)
    hardware = hardware or detect_hardware()
    profile = profile or recommended_profile(hardware)
    cache_target, threads_target = profile_targets(profile, hardware)
    report = apply_low_memory_profile(project, operator_schemas=operator_schemas, profile=profile)
    # Lors d'un changement de profil, distinguer les plafonds posés par le
    # Bridge d'un plafond manuel intervenu depuis. Les valeurs initiales
    # ne sont jamais remplacées ; un plafond manuel plus bas est respecté.
    applied = state.get("applied", {})
    cache = _integer(settings.value(TABLE_CACHE, 10000), 10000)
    if applied and cache == applied["cache"]:
        initial = state["values"][TABLE_CACHE]
        cache = _integer(initial["value"], 10000) if initial["present"] else 10000
    cache = min(cache, cache_target) if cache > 0 else cache_target
    threads = application.maxThreads()
    if applied and threads == applied["threads"]:
        threads = state["threads"]
    stored_threads = _integer(settings.value(MAX_THREADS, -1), -1)
    if applied and stored_threads == applied["threads_setting"]:
        initial = state["values"][MAX_THREADS]
        stored_threads = _integer(initial["value"], -1) if initial["present"] else -1
    for existing in (threads, stored_threads):
        if existing > 0:
            threads_target = min(threads_target, max(2, existing))
    # Sauvegarde avant toute préférence afin qu'un échec laisse un retour.
    if not has_settings_profile(settings):
        settings.setValue(SETTINGS_STATE, json.dumps(state))
    # QGIS enumValue lit la clé du QMetaEnum, pas seulement un index de combo.
    settings.setValue(TABLE_MODE, "ShowVisible")
    settings.setValue(TABLE_CACHE, cache)
    settings.setValue(MAX_THREADS, threads_target)
    application.setMaxThreads(threads_target)
    state["profile"] = profile
    state["applied"] = {"cache": cache, "threads": application.maxThreads(), "threads_setting": threads_target}
    settings.setValue(SETTINGS_STATE, json.dumps(state))
    _sync(settings)
    return report


def _restore_profile(project, settings, application):
    """Restaure le poste et le projet ouvert ; les autres projets restent tels quels."""
    raw = settings.value(SETTINGS_STATE, "")
    state = _decode(raw) if raw else None
    report = restore_low_memory_profile(project)
    if state is not None:
        for key, saved in state["values"].items():
            if saved["present"]:
                settings.setValue(key, saved["value"])
            else:
                settings.remove(key)
        application.setMaxThreads(state["threads"])
        settings.remove(SETTINGS_STATE)
        _sync(settings)
    return report


def apply_profile(project, settings, application, *, operator_schemas, profile=None, hardware=None):
    with _change(project, settings, application):
        return _apply_profile(project, settings, application, operator_schemas=operator_schemas,
                              profile=profile, hardware=hardware)


def restore_profile(project, settings, application):
    with _change(project, settings, application):
        return _restore_profile(project, settings, application)
