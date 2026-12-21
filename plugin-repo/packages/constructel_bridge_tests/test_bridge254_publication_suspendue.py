# ruff: noqa: F811 - fixtures importées d'autres modules de test (motif du dépôt)
"""Bridge 2.5.4 : publication et partage des ressources Processing suspendus
(revue sécurité IT du 21/12/2026).

Un seul interrupteur (``bridge_publication.PUBLICATION_SUSPENDUE``, livré à
True) masque ou refuse tout ce qui publie, met à jour, partage ou ajoute à
une collection ; le retrait (supprimer mes ressources, retirer d'une
collection, retirer des membres, quitter, supprimer une collection, « J'ai
vu ») reste permis, y compris quand la base a retiré les droits de
publication (Farois mig 670). Un refus 42501 de la base (EXECUTE retiré)
donne un message clair, jamais une trace.

La fixture autouse ``publication_active`` (conftest) désactive l'interrupteur
pour les tests historiques ; ici, ``suspendue`` le remet à True.
"""
from __future__ import annotations

import ast
import types
from dataclasses import replace
from pathlib import Path

import pytest

from constructel_bridge import bridge_collections_sql as sql
from constructel_bridge import bridge_collections_store as store
from constructel_bridge import bridge_publication
from constructel_bridge.bridge_collections_store import CollOutcome
from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.test_bridge24_collections_controller import (  # noqa: F401 - fixture
    _dock_snapshot,
    ctl,
)

PLUGIN_DIR = Path(__file__).resolve().parent.parent / "constructel_bridge"
MESSAGE_FR = "Le partage de scripts est suspendu ; les scripts validés sont distribués par l'IT."

# Droits laissés par la migration Farois 670 : lecture + retrait, sans publication ni partage.
REVOKED_670 = ("resource_save", "collection_create", "collection_update", "item_add",
               "collection_set_share_project", "collection_set_qgis_project", "members_set")
CAPS_670 = sql.parse_caps([("s", "signature", True)]
                          + [("f", name, key not in REVOKED_670) for key, name in sql.FN.items()])


@pytest.fixture
def suspendue(monkeypatch):
    monkeypatch.setattr(bridge_publication, "PUBLICATION_SUSPENDUE", True)
    return bridge_publication


# -- interrupteur -----------------------------------------------------------------------------

def test_valeur_livree_suspendue_et_documentee():
    """La valeur LIVRÉE (fichier source, pas l'attribut patché par conftest) est True."""
    source = (PLUGIN_DIR / "bridge_publication.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    values = [node.value.value for node in tree.body
              if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PUBLICATION_SUSPENDUE"
                                                      for t in node.targets)]
    assert values == [True]
    doc = ast.get_docstring(tree)
    assert "21/12/2026" in doc and "670" in doc and "Supprimer de Bridge" in doc


def test_module_pur_sans_qt_ni_qgis():
    tree = ast.parse((PLUGIN_DIR / "bridge_publication.py").read_text(encoding="utf-8"))
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
                for alias in node.names} | {node.module for node in ast.walk(tree)
                                            if isinstance(node, ast.ImportFrom) and node.module}
    assert not any(name.startswith(("qgis", "PyQt")) for name in imported), imported


def test_entrees_de_publication_refusees_seulement_si_suspendue(suspendue, monkeypatch):
    for spec in ("add", "update", "new", "add_existing"):
        assert suspendue.spec_allowed(spec) is False
    for spec in ("manage", "delete"):
        assert suspendue.spec_allowed(spec) is True
    monkeypatch.setattr(bridge_publication, "PUBLICATION_SUSPENDUE", False)
    assert all(bridge_publication.spec_allowed(s) for s in ("add", "update", "new", "add_existing"))


# -- base : 42501 et capacités ----------------------------------------------------------------

def test_42501_sans_hint_classe_en_suspension_avec_hint_inchange():
    assert store.classify(f24.PgError("42501", message="permission denied for function x")).status \
        == sql.STATUS_PRIVILEGE
    assert store.classify(f24.PgError("42501", hint="INCONNU")).status == sql.STATUS_DENIED
    assert store.classify(f24.PgError("42501", hint=sql.HINT_NOT_OWNER)).status == sql.STATUS_DENIED


def test_ecriture_refusee_42501_rend_un_refus_sans_lever():
    conn = f24.FakeConn({sql.FN["resource_save"]: f24.PgError("42501", message="permission denied for function")})
    request = store.SaveRequest(None, "Export B1", "script", b"x", None, (), None, "c1")
    logs = []
    outcome = store.save_resource(conn, request, log=logs.append)
    assert outcome.status == sql.STATUS_PRIVILEGE and logs


def test_capacites_apres_migration_670_lecture_et_retrait_seulement():
    assert CAPS_670.read and CAPS_670.withdraw
    assert not CAPS_670.publish and not CAPS_670.manage
    full = sql.parse_caps([("s", "signature", True)] + [("f", name, True) for name in sql.FN.values()])
    assert full.read and full.publish and full.manage and full.withdraw


def test_message_traduit_sans_code_serveur(ctl):
    from constructel_bridge.i18n.translations import TRANSLATIONS

    assert TRANSLATIONS["fr"]["coll.publication_suspended"] == MESSAGE_FR
    assert "suspended" in TRANSLATIONS["en"]["coll.publication_suspended"]
    assert TRANSLATIONS["pt"]["coll.publication_suspended"].strip()
    for lang in ("fr", "en", "pt"):
        assert "42501" not in TRANSLATIONS[lang]["coll.publication_suspended"]
    assert ctl.mod.outcome_message(CollOutcome(sql.STATUS_PRIVILEGE)) == ctl.tr("coll.publication_suspended")


# -- contrôleur : publication refusée, retrait conservé ----------------------------------------

def test_suspendue_publier_creer_ajouter_refuses_sans_dialogue_ni_requete(ctl, suspendue):
    _dock_snapshot(ctl)
    ctl.dialogs.resource_file = str(ctl.tmp / "Export_B1.py")
    assert ctl.publish(ctl.src) is False
    assert ctl.new_collection(ctl.src) is None
    assert ctl.controller.add_existing("r1") is False
    assert ctl.controller.publish_file() is False
    ctl.controller.update_resource("r1")
    assert ctl.dialogs.opened == [] and ctl.store.writes() == [] and ctl.store.count("item_add") == 0
    assert ctl.bar.infos == [ctl.tr("coll.publication_suspended")] * 5
    assert ctl.controller.available() is False
    assert ctl.controller.eligible("script", "exportb1", ctl.src.path) is False


def test_suspendue_supprimer_retirer_j_ai_vu_conserves(ctl, suspendue):
    _dock_snapshot(ctl)
    assert ctl.controller.delete_resource("r1") is True
    ctl.controller.remove_item("c1", "r1")
    ctl.controller.acknowledge("c1", "r1")
    assert ctl.store.calls_of("delete_resource") == ["r1"]
    assert ctl.store.calls_of("item_remove") == [("c1", "r1")]
    assert ctl.store.calls_of("item_acknowledge") == [("c1", "r1")]


def test_base_670_retrait_conserve_et_ressource_resolue(ctl, suspendue):
    """Base sans droit de publication (670) : publish/manage faux, withdraw vrai."""
    ctl.session_view = replace(ctl.session_view, caps=CAPS_670)
    _dock_snapshot(ctl)
    ctl.controller.refresh()
    assert ctl.controller.can_withdraw() and ctl.controller.can_manage() and ctl.controller.readable()
    shared = "constructel"
    rid = "06290000-0000-4000-8000-000000000611"
    ctl.snapshot_is(collections=[f24.collection_row(id="c1", name="Outils GoFiber")],
                    items=[f24.item_row(collection_id="c1", resource_id=rid, is_mine=True)],
                    resources=[f24.resource_row(id=rid, name="Export B1", is_owner=True, collection_ids=["c1"])])
    ctl.controller.refresh()
    from constructel_bridge.bridge_resources_shared import shared_algorithm_name

    name = shared_algorithm_name(rid, "export_b1")
    assert ctl.controller.owned_resource(shared, name, None) == rid
    assert ctl.controller.shared_resource(name) == rid
    assert ctl.controller.delete_resource(rid) is True


def test_gerer_ouvre_en_retrait_seul_avec_l_avis_de_suspension(ctl, suspendue):
    ctl.session_view = replace(ctl.session_view, caps=CAPS_670)
    _dock_snapshot(ctl)
    played = []
    ctl.dialogs.on_manage = lambda dialog: played.append(dialog)
    assert ctl.manage("c1") is True
    assert ctl.dialogs.manage_dialog.problems[0] == ctl.tr("coll.publication_suspended")


def test_gerer_sans_collection_ne_propose_plus_d_en_creer(ctl, suspendue):
    ctl.snapshot_is(collections=[])
    assert ctl.manage(None) is False
    assert ctl.asked == [] and ("new",) not in ctl.dialogs.opened


def test_gerer_partage_refuse_retrait_de_membres_permis(ctl, suspendue):
    collection = f24.collection_row(id="c1", name="Outils GoFiber", version=4)
    ctl.snapshot_is(collections=[collection])
    ctl.store.answers["members_list"] = [[f24.member("jlemaire", "reader"), f24.member("amartin", "reader")]]
    # partage (lecteur ajouté) : rien n'est écrit, message de suspension dans le dialogue
    ctl.manage_save("c1", members=(("jlemaire", "reader"), ("amartin", "reader"), ("nouveau", "reader")))
    assert ctl.store.writes() == []
    assert ctl.dialogs.manage_dialog.problems[-1] == ctl.tr("coll.publication_suspended")
    # réglages (renommer) : partage aussi, refusé
    ctl.manage_save("c1", name="Autre nom")
    assert ctl.store.writes() == []
    # retrait d'un membre seul : permis
    ctl.manage_save("c1", members=(("jlemaire", "reader"),))
    assert ctl.store.writes() == [("members_remove", "c1", ["amartin"])]


def test_gerer_mettre_a_jour_refuse(ctl, suspendue):
    _dock_snapshot(ctl)
    ctl.links.record(str(ctl.tmp / "Export_B1.py"), "r1", [])
    ctl.dialogs.on_manage = lambda dialog: dialog.callbacks.update_resource("r1")
    ctl.manage("c1")
    assert ("add", "update") not in ctl.dialogs.opened and ctl.store.writes() == []
    assert ctl.dialogs.manage_dialog.problems[-1] == ctl.tr("coll.publication_suspended")


def test_ancienne_version_menu_encore_affiche_refus_42501_message_clair(ctl):
    """Publication active côté poste (version précédente, ou capacités lues avant
    la 670) : la base refuse en 42501 -> message de suspension, pas de trace."""
    ctl.store.answers["save_resource"] = [store.classify(f24.PgError("42501", message="permission denied"))]
    ctl.dialogs.max_runs = 1
    assert ctl.publish(ctl.src) is False
    assert ctl.dialogs.problems == [ctl.tr("coll.publication_suspended")]
    assert "permission denied" not in " ".join(ctl.dialogs.problems)


# -- menus : boîte à outils, Explorateur ------------------------------------------------------

def _handlers(calls, **kw):
    from constructel_bridge.bridge_toolbox_hooks import ToolboxHandlers

    return ToolboxHandlers(
        eligible=lambda *a: True, choice=lambda src: "add",
        add=lambda src: calls.append("add"), update=lambda src: calls.append("update"),
        new=lambda src: calls.append("new"), manage=kw.get("manage", lambda *a: calls.append("manage")),
        log=lambda m: calls.append(("log", m)), error=lambda m: calls.append(("error", m)),
        owned=kw.get("owned"), shared=kw.get("shared"), delete=kw.get("delete"),
        add_existing=kw.get("add_existing"), shared_collection=kw.get("shared_collection"))


def test_boite_a_outils_entrees_de_publication_absentes(bp18, suspendue):
    from constructel_bridge import bridge_toolbox_hooks as th

    assert th.active_specs() == (th.SPEC_MANAGE, th.SPEC_DELETE)
    calls = []
    handlers = _handlers(calls, owned=lambda *a: "r1", shared=lambda name: "r1",
                         delete=lambda rid: calls.append(("delete", rid)),
                         add_existing=lambda rid: calls.append(("add_existing", rid)))
    name = "r06290000_export"
    for spec in (th.SPEC_ADD, th.SPEC_UPDATE, th.SPEC_NEW, th.SPEC_ADD_EXISTING):
        logic = th._Logic(spec, handlers)
        assert logic.visible(th.SHARED_PROVIDER, name) is False
        logic.trigger(th.SHARED_PROVIDER, name)   # appel forcé : message, aucune écriture
    assert calls == [("error", th.tr("coll.publication_suspended"))] * 4
    assert th._Logic(th.SPEC_DELETE, handlers).visible(th.SHARED_PROVIDER, name) is True
    th._Logic(th.SPEC_DELETE, handlers).trigger(th.SHARED_PROVIDER, name)
    assert calls[-1] == ("delete", "r1")


def test_boite_a_outils_publication_active_entrees_completes(bp18):
    from constructel_bridge import bridge_toolbox_hooks as th

    assert th.active_specs() == th.SPECS


def test_explorateur_aucune_entree_sur_un_fichier(bp18, suspendue):
    from constructel_bridge import bridge_browser_hooks as bh

    class Menu:
        def __init__(self):
            self.added = []

        def addSeparator(self):  # noqa: N802 - API Qt
            self.added.append("-")

        def addAction(self, text):  # noqa: N802 - API Qt
            self.added.append(text)
            return types.SimpleNamespace(triggered=types.SimpleNamespace(connect=lambda *_a: None))

    class Item:
        def path(self):
            return "/w/scripts/export_b1.py"

    calls, menu = [], Menu()
    bh.populate_menu(_handlers(calls), "/profil", Item(), menu, None)
    assert menu.added == [] and calls == []
    bh._run(_handlers(calls), "add", object())
    assert calls == [("error", bh.tr("coll.publication_suspended"))]
