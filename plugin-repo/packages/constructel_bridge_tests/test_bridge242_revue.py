"""Bridge 2.4.2, corrections de la revue indépendante de la PR #64.

- messages de la barre : gardés, remplacés (jamais empilés), retirés quand
  leur objet est traité ou que l'état change, retirés au déchargement ; un
  message déjà fermé par l'utilisateur ne fait pas lever ``popWidget`` ;
- visibilité élargie : mémorisée seulement si l'annonce a été affichée ;
- journal : onglet « Constructel Bridge » quand l'API le permet ;
- sous-menu Ressources retraduit au changement de langue ;
- lecture : ``_syncing`` relâché si le lancement de la tâche échoue.
"""
from __future__ import annotations

import pytest

from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.test_bridge23_resources_wiring import res  # noqa: F401 -- fixture
from constructel_bridge_tests.test_bridge242_resources_sans_dock import (  # noqa: F401 -- fixture
    WidgetBar,
    ctl,
    ctl_tr,
    notices,
    sync,
)
from constructel_bridge_tests.test_bridge24_resources_sync import R1, R2, rrow


def live(bar):
    """Messages encore affichés : poussés et pas retirés."""
    return [item for item, _level, _duration in bar.pushed if item not in bar.popped]


class ClosedItemBar(WidgetBar):
    """``popWidget`` sur un message que l'utilisateur a déjà fermé : sip lève
    « wrapped C/C++ object … has been deleted »."""

    def __init__(self):
        super().__init__()
        self.closed = set()

    def popWidget(self, item):
        if id(item) in self.closed:
            raise RuntimeError("wrapped C/C++ object of type QgsMessageBarItem has been deleted")
        super().popWidget(item)


# -- point 2 : messages de la barre ------------------------------------------------------------

def test_dechargement_retire_les_messages_affiches(ctl):
    sync(ctl, rrow(R2, mine=False))
    bar = ctl._iface.bar
    assert len(live(bar)) == 1
    ctl.unload()
    assert live(bar) == []


def test_nouvelle_annonce_remplace_la_precedente(ctl):
    sync(ctl, rrow(R2, mine=False))
    sync(ctl, rrow(R2, version=2, mine=False))          # nouvelle version : nouvelle annonce
    bar = ctl._iface.bar
    assert len(bar.pushed) == 2
    assert live(bar) == [bar.pushed[1][0]]               # l'ancienne est retirée, pas empilée


def test_message_retire_quand_tout_est_approuve_par_le_menu(ctl):
    sync(ctl, rrow(R2, mine=False))
    bar = ctl._iface.bar
    ctl.trust_answer = True
    ctl._menu_actions["review"].triggered.emit(False)
    assert ctl.trust_dialogs == [R2]
    assert live(bar) == []


def test_message_garde_si_rien_n_est_approuve(ctl):
    sync(ctl, rrow(R2, mine=False))
    ctl._menu_actions["review"].triggered.emit(False)    # « Annuler »
    assert len(live(ctl._iface.bar)) == 1


def test_message_retire_quand_l_etat_change(ctl):
    sync(ctl, rrow(R2, mine=False))
    sync(ctl, rrow(R1))                                  # plus rien à approuver
    assert live(ctl._iface.bar) == []


def test_visibilite_elargie_retiree_une_fois_vue(ctl):
    c1 = f24.collection_row(id="c1", name="Outils GoFiber", my_role="contributor")
    mine = rrow(R1)
    ctl.collections.snapshots = [f24.snapshot(collections=[c1], resources=[mine], items=[
        f24.item_row(collection_id="c1", resource_id=R1, is_mine=True, widened=True)])]
    ctl.request_sync("connect")
    bar = ctl._iface.bar
    assert notices(ctl) == [ctl_tr("res.widened_notice", count=1)] and len(live(bar)) == 1
    ctl.collections.snapshots = [f24.snapshot(collections=[c1], resources=[mine], items=[
        f24.item_row(collection_id="c1", resource_id=R1, is_mine=True, widened=False)])]
    ctl.clock.t += 120
    ctl.request_sync("refresh")
    assert live(bar) == []


def test_message_deja_ferme_par_l_utilisateur_sans_exception(ctl):
    ctl._iface.bar = ClosedItemBar()
    sync(ctl, rrow(R2, mine=False))
    bar = ctl._iface.bar
    bar.closed.add(id(bar.pushed[0][0]))
    sync(ctl, rrow(R2, version=2, mine=False))           # remplacement : popWidget lève, rien ne casse
    assert len(bar.pushed) == 2
    bar.closed.add(id(bar.pushed[1][0]))
    ctl.unload()                                         # déchargement : idem, et il va au bout
    assert ctl._provider is None and ctl._menu is None
