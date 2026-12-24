"""Bridge 2.5.11 : la vue enregistree d'un projet survit a la reparation des couches."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from constructel_bridge import bridge_project_compat as bpc


class _Rect(tuple):
    def isEmpty(self):
        return self[2] <= self[0] or self[3] <= self[1]


class _View:
    def __init__(self, extent):
        self._extent, self.sets, self.refreshed = _Rect(extent), 0, 0

    def extent(self):
        return self._extent

    def setExtent(self, extent):
        self._extent, self.sets = _Rect(extent), self.sets + 1

    def refresh(self):
        self.refreshed += 1


SAVED, FULL = (150000, 165000, 151000, 166000), (0, 0, 300000, 250000)


def test_view_is_put_back_when_the_repair_moves_it():
    canvas = _View(SAVED)
    with bpc.keep_view(canvas):
        canvas.setExtent(FULL)  # QGIS : premiere couche valide -> etendue totale
    assert canvas.extent() == SAVED
    assert canvas.refreshed == 1


def test_view_is_left_alone_when_nothing_moved():
    canvas = _View(SAVED)
    with bpc.keep_view(canvas):
        pass
    assert (canvas.sets, canvas.refreshed) == (0, 0)


def test_empty_view_is_not_restored():
    canvas = _View((0, 0, 0, 0))
    with bpc.keep_view(canvas):
        canvas.setExtent(FULL)
    assert canvas.extent() == FULL


def test_no_canvas_is_accepted():
    with bpc.keep_view(None):
        pass


def _repair_plugin(canvas, fix, relocate=lambda: None):
    logs = []
    plugin = SimpleNamespace(iface=SimpleNamespace(mapCanvas=lambda: canvas), logs=logs,
                             _log=lambda msg, *a: logs.append(msg),
                             _fix_layer_credentials=fix, _relocate_projet_layers=relocate)
    return plugin


def test_repairing_the_layers_keeps_the_view(bp18):
    canvas = _View(SAVED)
    plugin = _repair_plugin(canvas, lambda: canvas.setExtent(FULL), lambda: canvas.setExtent(FULL))
    bp18.ConstructelBridgePlugin._repair_layer_sources(plugin)
    assert canvas.extent() == SAVED


def test_a_failed_repair_still_keeps_the_view_and_relocates(bp18):
    canvas, relocated = _View(SAVED), []

    def broken():
        canvas.setExtent(FULL)
        raise RuntimeError("base injoignable")

    plugin = _repair_plugin(canvas, broken, lambda: relocated.append(1))
    bp18.ConstructelBridgePlugin._repair_layer_sources(plugin)
    assert canvas.extent() == SAVED and relocated == [1]
    assert any("base injoignable" in m for m in plugin.logs)


@pytest.mark.parametrize("entry", ["_on_project_read", "_apply_project_hooks"])
def test_both_entry_points_repair_through_the_guard(bp18, entry):
    import inspect

    source = inspect.getsource(getattr(bp18.ConstructelBridgePlugin, entry))
    assert "self._repair_layer_sources()" in source
    assert "self._fix_layer_credentials()" not in source
