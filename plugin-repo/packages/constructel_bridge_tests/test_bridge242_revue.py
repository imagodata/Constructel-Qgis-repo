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


# -- point 3 : changement de langue -------------------------------------------------------------

def test_changement_de_langue_retraduit_le_sous_menu(ctl):
    from constructel_bridge.i18n import get_language, set_language, tr

    previous = get_language()
    try:
        set_language("pt")
        ctl.retranslate()
        menu, actions = ctl._menu, ctl._menu_actions
        assert menu.title == tr("menu.resources") == "Recursos Constructel"
        assert menu.menuAction().text == tr("menu.resources")
        assert actions["status"].text == tr("res.status_never")
        for key in ("refresh", "new_collection", "manage", "publish_file", "log"):
            assert actions[key].text == ctl_tr_lang(key), key
        assert actions["review"].text == tr("res.menu_review")
    finally:
        set_language(previous)


def ctl_tr_lang(key):
    from constructel_bridge import bridge_resources as br

    return br.menu_label(key)


def test_changement_de_langue_du_plugin_retraduit_les_ressources(bp18):
    from types import SimpleNamespace

    calls = []
    fake = SimpleNamespace(_actions=[], _update_mode_indicator=lambda: None, _show_banner=lambda: None,
                           _show_blocking_error=lambda: None,
                           _osiris_filter=SimpleNamespace(refresh_action=lambda: calls.append("osiris")),
                           _resources=SimpleNamespace(retranslate=lambda: calls.append("resources")))
    bp18.ConstructelBridgePlugin._refresh_action_labels(fake)
    assert calls == ["osiris", "resources"]                # 2.5.0 : bascule OSIRIS et sous-menu Ressources
    fake._resources = None                               # ressources indisponibles : rien
    bp18.ConstructelBridgePlugin._refresh_action_labels(fake)


# -- point 4 : état « annoncé » mémorisé seulement si l'annonce a été affichée -----------------

class BrokenBar(WidgetBar):
    def createMessage(self, title, text):
        raise RuntimeError("barre indisponible")

    def pushInfo(self, title, text):
        raise RuntimeError("barre indisponible")


def _widened_snapshot(widened=True):
    c1 = f24.collection_row(id="c1", name="Outils GoFiber", my_role="contributor")
    return f24.snapshot(collections=[c1], resources=[rrow(R1)], items=[
        f24.item_row(collection_id="c1", resource_id=R1, is_mine=True, widened=widened)])


def test_visibilite_elargie_sans_gestion_annoncee_quand_elle_revient(ctl):
    controller = ctl.collections
    ctl._collections = None                              # gestion absente : rien n'est affiché
    ctl.collections.snapshots = [_widened_snapshot()]
    ctl._sync_collections = lambda: ctl._apply_snapshot(ctl.collections.snapshots[-1])
    ctl.request_sync("connect")
    assert notices(ctl) == []
    ctl._collections = controller
    ctl.clock.t += 120
    ctl.request_sync("refresh")
    assert notices(ctl) == [ctl_tr("res.widened_notice", count=1)]


def test_annonce_non_affichee_retentee_a_la_lecture_suivante(ctl):
    good = ctl._iface.bar
    ctl._iface.bar = BrokenBar()
    ctl.collections.snapshots = [_widened_snapshot()]
    ctl.request_sync("connect")
    sync_pending = rrow(R2, mine=False)
    ctl._iface.bar = good
    ctl.collections.snapshots = [_widened_snapshot()]
    ctl.clock.t += 120
    ctl.request_sync("refresh")
    assert notices(ctl) == [ctl_tr("res.widened_notice", count=1)]
    ctl._iface.bar = BrokenBar()
    sync(ctl, sync_pending)
    ctl._iface.bar = good
    sync(ctl, sync_pending)
    assert ctl_tr("res.pending_notice", count=1) in notices(ctl)


# -- point 5 : « Journal des ressources » ouvre l'onglet du Bridge si l'API le permet ----------

def test_journal_ouvre_l_onglet_constructel_bridge(ctl):
    opened = []
    ctl._iface.openMessageLog = lambda tabName="": opened.append(tabName)   # noqa: N803 -- API QGIS
    ctl._menu_actions["log"].triggered.emit(False)
    assert opened == ["Constructel Bridge"]


def test_journal_sans_argument_d_onglet_repli(ctl):
    opened = []

    def old_api():                                       # QGIS sans paramètre tabName : TypeError de sip
        opened.append("")

    ctl._iface.openMessageLog = old_api
    ctl.logs.clear()
    ctl._menu_actions["log"].triggered.emit(False)
    assert opened == [""] and ctl.logs == []


# -- point 7 : lancement de la lecture en échec --------------------------------------------------

def test_lancement_de_la_tache_en_echec_relache_la_lecture(ctl):
    def broken(fn, on_finished):
        raise RuntimeError("QgsTaskManager indisponible")

    ctl._run_task = broken
    ctl.logs.clear()
    assert ctl.request_sync("refresh") is False
    assert ctl._syncing is False and ctl._task is None
    assert ctl._menu_actions["refresh"].isEnabled()
    assert any("QgsTaskManager indisponible" in line for line in ctl.logs)
    ctl._run_task = lambda fn, done: done(None, fn(None))
    ctl.clock.t += 120
    assert ctl.request_sync("refresh") is True          # une nouvelle lecture reste possible
