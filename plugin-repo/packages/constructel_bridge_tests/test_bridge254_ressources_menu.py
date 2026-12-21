# ruff: noqa: F811 - fixtures importées d'autres modules de test (motif du dépôt)
"""Bridge 2.5.4 : sous-menu Ressources Constructel, publication suspendue.
« Publier un fichier… » et « Nouvelle collection Bridge… » sont masqués ;
« Gérer les collections Bridge… » suit la capacité de retrait (``can_manage``)."""
from __future__ import annotations

import pytest

from constructel_bridge import bridge_publication
from constructel_bridge_tests.test_bridge23_resources_wiring import (  # noqa: F401 - fixtures
    Clock,
    Iface,
    res,
)
from constructel_bridge_tests.test_bridge24_resources_sync import R1_V1, ctl, snap  # noqa: F401 - fixture


@pytest.fixture
def suspendue(monkeypatch):
    monkeypatch.setattr(bridge_publication, "PUBLICATION_SUSPENDUE", True)


def test_entrees_de_publication_masquees_gerer_conserve(ctl, suspendue):
    ctl.collections.snapshots = [snap(R1_V1)]
    ctl.request_sync("connect")
    ctl._menu.aboutToShow.emit()
    for key in ("new_collection", "publish_file"):
        assert not ctl._menu_actions[key].isVisible() and not ctl._menu_actions[key].isEnabled()
    assert ctl._menu_actions["manage"].isVisible() and ctl._menu_actions["manage"].isEnabled()
    # appel forcé (raccourci, ancienne référence) : le contrôleur est appelé, c'est lui qui refuse
    ctl.on_menu("publish_file")
    assert ctl.collections.calls[-1] == ("publish_file",)


def test_publication_active_entrees_visibles(ctl):
    ctl.collections.snapshots = [snap(R1_V1)]
    ctl.request_sync("connect")
    ctl._menu.aboutToShow.emit()
    for key in ("new_collection", "publish_file", "manage"):
        assert ctl._menu_actions[key].isVisible() and ctl._menu_actions[key].isEnabled()
