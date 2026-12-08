"""Bridge 2.4 (collections, PR A, tâche 6) : contrôleur des collections —
publier, mettre à jour, créer une collection, conflits et refus traduits.
Store et dialogues factices, aucune base."""
from __future__ import annotations

import importlib
import types
from dataclasses import replace

import pytest

from constructel_bridge import bridge_collections_sql as sql
from constructel_bridge.bridge_collections_store import CollOutcome, SaveRequest
from constructel_bridge.bridge_resources_publish import PublishSource
from constructel_bridge_tests import fakes24 as f24

SCRIPT = ("from qgis.core import QgsProcessingAlgorithm\n"
          "class ExportB1(QgsProcessingAlgorithm):\n    pass\n")
CHOICE_OVERWRITE, CHOICE_RENAME, CHOICE_CANCEL = "overwrite", "rename", "cancel"


class FakeStore:
    """Store programmable : ``answers[nom]`` = liste de réponses consommées
    dans l'ordre (la dernière est rejouée) ; journal des appels sans la connexion."""

    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.answers = {}
        self.calls = []

    def _answer(self, name, default):
        queue = self.answers.get(name)
        if not queue:
            return default
        return queue.pop(0) if len(queue) > 1 else queue[0]

    def _log(self, name, args):
        self.calls.append((name, args))

    def calls_of(self, name):
        return [args[0] if len(args) == 1 else args for n, args in self.calls if n == name]

    def count(self, name):
        return sum(1 for n, _ in self.calls if n == name)

    def read_snapshot(self, conn, log=None):
        self._log("read_snapshot", ())
        return self.snapshot

    def save_resource(self, conn, request, log=None):
        self._log("save_resource", (request,))
        return self._answer("save_resource", CollOutcome("ok", value=(request.resource_id or "r1",
                                                                      (request.expected_version or 0) + 1, "s" * 64)))

    def fetch_resource(self, conn, resource_id, log=None):
        self._log("fetch_resource", (resource_id,))
        return self._answer("fetch_resource", None)

    def create_collection(self, conn, name, description, projet_id, share_project, log=None):
        self._log("create_collection", (name, description, projet_id, share_project))
        return self._answer("create_collection", CollOutcome("ok", value=("c9", 1)))

    def members_set(self, conn, collection_id, logins, role, log=None):
        self._log("members_set", (collection_id, list(logins), role))
        return self._answer("members_set", CollOutcome("ok", value=len(logins)))

    def set_qgis_project(self, conn, collection_id, name, log=None):
        self._log("set_qgis_project", (collection_id, name))
        return self._answer("set_qgis_project", CollOutcome("ok", value=name))

    # -- PR B : gestion ------------------------------------------------------------------
    WRITES = ("save_resource", "create_collection", "update_collection", "set_share_project", "set_qgis_project",
              "members_remove", "members_set", "delete_collection", "leave", "item_remove", "item_acknowledge")

    def writes(self):
        return [(n, *args) for n, args in self.calls if n in self.WRITES]

    def update_collection(self, conn, collection_id, name, description, expected_version, log=None):
        self._log("update_collection", (collection_id, name, description, expected_version))
        return self._answer("update_collection", CollOutcome("ok", value=expected_version + 1))

    def set_share_project(self, conn, collection_id, flag, log=None):
        self._log("set_share_project", (collection_id, flag))
        return self._answer("set_share_project", CollOutcome("ok", value=flag))

    def members_remove(self, conn, collection_id, logins, log=None):
        self._log("members_remove", (collection_id, list(logins)))
        return self._answer("members_remove", CollOutcome("ok", value=len(logins)))

    def members_list(self, conn, collection_id, log=None):
        self._log("members_list", (collection_id,))
        return self._answer("members_list", [])

    def delete_collection(self, conn, collection_id, log=None):
        self._log("delete_collection", (collection_id,))
        return self._answer("delete_collection", CollOutcome("ok", value=True))

    def leave(self, conn, collection_id, log=None):
        self._log("leave", (collection_id,))
        return self._answer("leave", CollOutcome("ok", value=True))

    def item_remove(self, conn, collection_id, resource_id, log=None):
        self._log("item_remove", (collection_id, resource_id))
        return self._answer("item_remove", CollOutcome("ok", value=True))

    def item_acknowledge(self, conn, collection_id, resource_id, log=None):
        self._log("item_acknowledge", (collection_id, resource_id))
        return self._answer("item_acknowledge", CollOutcome("ok", value=True))

    # -- PR C : actions du dock -----------------------------------------------------------
    def delete_resource(self, conn, resource_id, log=None):
        self._log("delete_resource", (resource_id,))
        return self._answer("delete_resource", CollOutcome("ok", value=True))

    def item_add(self, conn, collection_id, resource_id, log=None):
        self._log("item_add", (collection_id, resource_id))
        return self._answer("item_add", CollOutcome("ok", value=True))

    def apply_steps(self, conn, steps, log=None):
        done = 0
        for function, args in steps:
            outcome = function(conn, *args, log=log)
            if outcome.status != "ok":
                return replace(outcome, value=done)
            done += 1
        return CollOutcome("ok", value=done)


class FakeAddDialog:
    def __init__(self, owner, args):
        self.owner = owner
        self.args = args
        self.problems = owner.problems
        self.runs = 0

    def exec(self):
        self.runs += 1
        return 0 if self.runs > self.owner.max_runs else 1

    def form(self):
        return self.owner.next_form

    def show_problem(self, text):
        self.problems.append(text)


class FakeNewDialog:
    def __init__(self, owner):
        self.owner = owner
        self.runs = 0

    def exec(self):
        self.runs += 1
        return 1 if self.owner.next_new is not None and self.runs == 1 else 0

    def request(self):
        return self.owner.next_new

    def show_problem(self, text):
        self.owner.problems.append(text)


class FakeConflict:
    def __init__(self, choice):
        self._choice = choice

    def exec(self):
        return 1

    def choice(self):
        return self._choice


class FakeDialogs:
    def __init__(self, ctl_module):
        self.mod = ctl_module
        self.opened = []
        self.problems = []
        self.next_form = None
        self.next_new = None
        self.conflict_choice = CHOICE_CANCEL
        self.conflicts = []
        self.preselected = "unset"
        self.max_runs = 3
        self.add_args = []

    def add(self, title_name, mode, collections, present_in, initial, pick_files, new_collection, parent=None):
        self.opened.append(("add", mode))
        self.preselected = initial.collection_id
        self.add_args.append(types.SimpleNamespace(title=title_name, mode=mode, collections=list(collections),
                                                   present=tuple(present_in), initial=initial,
                                                   new_collection=new_collection))
        if self.next_form is None:
            self.next_form = self.mod.PublishForm("c1", initial.name, initial.description, ())
        return FakeAddDialog(self, None)

    def new(self, projets, qgis_projects, search, parent=None):
        self.opened.append(("new",))
        return FakeNewDialog(self)

    def conflict(self, name, creating, detail, parent=None):
        self.conflicts.append((name, creating))
        return FakeConflict(self.conflict_choice)

    def pick_files(self, parent=None):
        return []

    def manage(self, snapshot, selected_id, projets, qgis_projects, callbacks, parent=None):
        self.opened.append(("manage", selected_id))
        self.manage_dialog = FakeManageDialog(self, snapshot, selected_id, callbacks)
        return self.manage_dialog

    def pick_resource_file(self, parent=None):
        self.picked = getattr(self, "picked", 0) + 1
        return getattr(self, "resource_file", None)

    def choose_collection(self, collections, parent=None):
        self.choices = [c.id for c in collections]
        return getattr(self, "chosen", None)


class FakeManageDialog:
    """« Gérer » : exec() joue ``owner.on_manage(dialog)`` (gestes de l'utilisateur)."""

    def __init__(self, owner, snapshot, selected_id, callbacks):
        self.owner = owner
        self.snapshot = snapshot
        self.selected = selected_id
        self.callbacks = callbacks
        self.problems = []
        self.reloads = []

    def exec(self):
        play = getattr(self.owner, "on_manage", None)
        if play is not None:
            play(self)
        return 0

    def reload(self, snapshot, selected_id, keep_edits=False):
        self.reloads.append(selected_id)
        self.keeps = getattr(self, "keeps", []) + [keep_edits]
        self.snapshot = snapshot

    def selected_id(self):
        return self.selected

    def show_problem(self, text):
        self.problems.append(text)


class FakeBar:
    def __init__(self):
        self.infos, self.warnings, self.successes = [], [], []

    def pushInfo(self, _title, text):
        self.infos.append(text)

    def pushWarning(self, _title, text):
        self.warnings.append(text)

    def pushSuccess(self, _title, text):
        self.successes.append(text)


ALL_CAPS = sql.CollectionCaps(True, True, True)


@pytest.fixture
def ctl(bp18, tmp_path):
    mod = importlib.import_module("constructel_bridge.bridge_collections")
    script = tmp_path / "Export_B1.py"
    script.write_text(SCRIPT, encoding="utf-8")
    snap = f24.snapshot(collections=[f24.collection_row(id="c1", name="Outils GoFiber", can_add=True)])
    store = FakeStore(snap)
    holder = types.SimpleNamespace(
        session_view=mod.SessionView(True, True, ALL_CAPS, (f24.projet("GOFIBER"),), ("Tracé Ixelles",), frozenset()),
        bar=FakeBar(), logs=[], asked=[], ask_answer=True)
    dialogs = FakeDialogs(mod)
    controller = mod.CollectionsController(
        conn=lambda: object(), db_read=lambda read, default=None: read(object()),
        session=lambda: holder.session_view, profile_dir=str(tmp_path / "profil"), parent=lambda: None,
        bar=lambda: holder.bar, log=holder.logs.append, dialogs=dialogs, store=store,
        search=lambda *a: [], ask=lambda title, text: (holder.asked.append((title, text)), holder.ask_answer)[1])
    holder.controller, holder.store, holder.dialogs, holder.mod = controller, store, dialogs, mod
    holder.src = PublishSource("script", "Export B1", str(script), None, "script", "exportb1")
    holder.tmp = tmp_path
    holder.tr = mod.tr
    holder.publish = controller.publish
    holder.new_collection = controller.new_collection
    holder.links = controller.links

    def snapshot_is(collections=(), items=(), resources=()):
        store.snapshot = f24.snapshot(collections=collections, items=items, resources=resources)

    def manage_save(collection_id, **changes):
        """Ouvre « Gérer » sur *collection_id* et enregistre le formulaire
        (réglages de l'instantané, membres lus, modifiés par *changes*)."""
        from constructel_bridge.bridge_collections_model import SettingsForm

        def play(dialog):
            c = next(x for x in store.snapshot.collections if x.id == collection_id)
            members = dialog.callbacks.members(collection_id)
            form = SettingsForm(c.name, c.description, c.share_project, c.attached_qgis_project,
                                tuple((m.username, m.role) for m in members) if members is not None else None)
            dialog.callbacks.save(collection_id, replace(form, **changes))

        dialogs.on_manage = play
        return controller.manage(collection_id)

    holder.snapshot_is, holder.manage_save, holder.manage = snapshot_is, manage_save, controller.manage
    return holder


def test_login_partage_aucun_dialogue_ni_requete(ctl):
    ctl.session_view = replace(ctl.session_view, nominative=False)
    assert ctl.publish(ctl.src) is False
    assert ctl.new_collection(ctl.src) is None
    assert ctl.bar.infos == [ctl.tr("coll.nominative_required")] * 2
    assert ctl.store.calls == [] and ctl.dialogs.opened == []


def test_hors_connexion_et_base_sans_629(ctl):
    ctl.session_view = replace(ctl.session_view, connected=False)
    assert ctl.publish(ctl.src) is False and ctl.bar.warnings == [ctl.tr("coll.offline")]
    ctl.session_view = replace(ctl.session_view, connected=True, caps=sql.NO_COLLECTION_CAPS)
    assert ctl.publish(ctl.src) is False
    assert ctl.store.calls == [] and ctl.dialogs.opened == [] and ctl.logs


def test_disponibilite_et_eligibilite(ctl):
    assert ctl.controller.available()
    ctl.session_view = replace(ctl.session_view, nominative=False)
    assert ctl.controller.available()          # login partagé : l'entrée apparaît et explique
    assert ctl.controller.eligible("script", "exportb1", str(ctl.src.path))
    assert not ctl.controller.eligible("native", "buffer", None)
    ctl.session_view = replace(ctl.session_view, caps=sql.NO_COLLECTION_CAPS)
    assert not ctl.controller.available() and not ctl.controller.eligible("script", "x", None)
    ctl.session_view = replace(ctl.session_view, caps=ALL_CAPS, connected=False)
    assert not ctl.controller.available()


def test_refresh_seulement_nominatif_avec_lecture(ctl):
    calls = []
    ctl.controller.add_listener(lambda: calls.append(1))
    assert ctl.controller.refresh() is ctl.store.snapshot and calls == [1]
    ctl.session_view = replace(ctl.session_view, nominative=False)
    assert ctl.controller.refresh() is None and ctl.store.count("read_snapshot") == 1
    assert ctl.controller.snapshot is None


def test_choix_sans_requete(ctl):
    ctl.controller.refresh()
    before = len(ctl.store.calls)
    assert ctl.controller.choice(ctl.src) == "add"
    ctl.store.snapshot = f24.snapshot(resources=[f24.resource_row(id="r1", name="Export B1", is_owner=True)])
    ctl.controller.refresh()
    before = len(ctl.store.calls)
    assert ctl.controller.choice(ctl.src) == "update" and len(ctl.store.calls) == before


def test_ajout_enregistre_lien_et_relit(ctl):
    style = ctl.tmp / "style" / "b1.qml"
    style.parent.mkdir()
    style.write_text("<qml/>", encoding="utf-8")
    ctl.dialogs.next_form = ctl.mod.PublishForm("c1", "Export B1", "", (str(style),))
    ctl.store.answers["save_resource"] = [CollOutcome("ok", value=("r1", 1, "s" * 64))]
    assert ctl.publish(ctl.src) is True
    req = ctl.store.calls_of("save_resource")[0]
    assert (req.collection_id, req.resource_id, [p for p, _ in req.files]) == ("c1", None, ["style/b1.qml"])
    assert req.content == SCRIPT.encode("utf-8") and req.kind == "script" and req.expected_version is None
    assert ctl.links.get(ctl.src.path).resource_id == "r1" and ctl.store.count("read_snapshot") >= 2
    assert ctl.bar.successes == [ctl.tr("coll.published", name="Export B1", collection="Outils GoFiber")]
    assert ctl.dialogs.add_args[0].mode == "add"


def test_mise_a_jour_identifiant_version_et_collections_deja_presentes(ctl):
    ctl.store.snapshot = f24.snapshot(
        collections=[f24.collection_row(id="c1", name="Outils GoFiber"), f24.collection_row(id="c2", name="Autre")],
        resources=[f24.resource_row(id="r7", name="Export B1", is_owner=True, version=3, description="d",
                                    collection_ids=["c1"])])
    ctl.dialogs.next_form = ctl.mod.PublishForm(None, "Export B1", "d", ())
    assert ctl.publish(ctl.src) is True
    args = ctl.dialogs.add_args[0]
    assert args.mode == "update" and [c.id for c in args.collections] == ["c2"] and args.present == ("Outils GoFiber",)
    assert args.initial.description == "d"
    req = ctl.store.calls_of("save_resource")[0]
    assert (req.resource_id, req.expected_version, req.collection_id) == ("r7", 3, None)
    assert ctl.bar.successes == [ctl.tr("coll.updated", name="Export B1")]


def test_nom_existant_propose_la_mise_a_jour(ctl):
    ctl.store.answers["save_resource"] = [CollOutcome("name_taken", value=("r7", 3), hint=sql.HINT_NAME_EXISTS),
                                          CollOutcome("ok", value=("r7", 4, "s" * 64))]
    ctl.dialogs.conflict_choice = CHOICE_OVERWRITE
    assert ctl.publish(ctl.src) is True
    retry = ctl.store.calls_of("save_resource")[1]
    assert (retry.resource_id, retry.expected_version, retry.collection_id) == ("r7", 3, "c1")
    assert ctl.dialogs.conflicts == [("Export B1", True)]


def test_nom_existant_autre_nom_rouvre_le_dialogue(ctl):
    ctl.store.answers["save_resource"] = [CollOutcome("name_taken", value=("r7", 3), hint=sql.HINT_NAME_EXISTS),
                                          CollOutcome("ok", value=("r8", 1, "s" * 64))]
    ctl.dialogs.conflict_choice = CHOICE_RENAME
    assert ctl.publish(ctl.src) is True
    assert ctl.dialogs.problems == [ctl.tr("coll.choose_other_name")]
    assert ctl.store.calls_of("save_resource")[1].resource_id is None


def test_conflit_de_version_ecraser_relit_la_version(ctl):
    ctl.store.snapshot = f24.snapshot(collections=[f24.collection_row(id="c1")],
                                      resources=[f24.resource_row(id="r7", name="Export B1", is_owner=True, version=3)])
    ctl.dialogs.next_form = ctl.mod.PublishForm(None, "Export B1", "", ())
    store = ctl.store
    original = store.save_resource

    def save(conn, request, log=None):
        out = original(conn, request, log)
        store.snapshot = f24.snapshot(collections=[f24.collection_row(id="c1")],
                                      resources=[f24.resource_row(id="r7", name="Export B1", is_owner=True, version=5)])
        return out

    store.save_resource = save
    store.answers["save_resource"] = [CollOutcome("conflict", hint=sql.HINT_VERSION_CONFLICT),
                                      CollOutcome("ok", value=("r7", 6, "s" * 64))]
    ctl.dialogs.conflict_choice = CHOICE_OVERWRITE
    assert ctl.publish(ctl.src) is True
    assert [r.expected_version for r in store.calls_of("save_resource")] == [3, 5]
    assert ctl.dialogs.conflicts == [("Export B1", False)]


def test_conflit_annule_rien(ctl):
    ctl.store.answers["save_resource"] = [CollOutcome("name_taken", value=("r7", 3), hint=sql.HINT_NAME_EXISTS)]
    ctl.dialogs.conflict_choice = CHOICE_CANCEL
    assert ctl.publish(ctl.src) is False and ctl.store.count("save_resource") == 1 and ctl.bar.successes == []


def test_refus_traduit_jamais_brut(ctl):
    ctl.store.answers["save_resource"] = [CollOutcome("denied", hint="X", message="permission denied for function fn_x")]
    ctl.publish(ctl.src)
    assert ctl.dialogs.problems[-1] == ctl.tr("coll.err_denied")
    assert "permission denied" not in " ".join(ctl.dialogs.problems)


@pytest.mark.parametrize("outcome,key,params", [
    (CollOutcome("not_contributor", hint="PRES_NOT_CONTRIBUTOR"), "coll.err_not_contributor", {}),
    (CollOutcome("gone", hint=sql.HINT_COLL_NOT_FOUND), "coll.err_coll_not_found", {}),
    (CollOutcome("gone", hint=sql.HINT_NOT_FOUND), "coll.err_resource_not_found", {}),
    (CollOutcome("denied", hint=sql.HINT_COLL_NOT_OWNER), "coll.err_coll_not_owner", {}),
    (CollOutcome("denied", hint=sql.HINT_NOT_OWNER), "coll.err_not_owner", {}),
    (CollOutcome("ineligible", count=2), "coll.err_ineligible", {"count": 2}),
    (CollOutcome("invalid", hint=sql.HINT_NOT_ATTACHED), "coll.err_not_attached", {}),
    (CollOutcome("invalid", hint=sql.HINT_BAD_PATH), "coll.err_bad_path", {}),
    (CollOutcome("invalid", hint=sql.HINT_KIND_FIXED), "coll.err_kind_fixed", {}),
    (CollOutcome("too_large", hint=sql.HINT_TOO_MANY_FILES), "coll.err_too_many_files", {}),
    (CollOutcome("successor_ineligible"), "coll.err_successor_ineligible", {}),
    (CollOutcome("nominative"), "coll.nominative_required", {}),
    (CollOutcome("error", message="boom"), "coll.err_error", {})])
def test_message_par_statut_et_hint(ctl, outcome, key, params):
    assert ctl.mod.outcome_message(outcome) == ctl.mod.tr(key, **params)


def test_joint_refuse_avant_tout_appel(ctl):
    bad = ctl.tmp / "x.exe"
    bad.write_bytes(b"x")
    ctl.dialogs.next_form = ctl.mod.PublishForm("c1", "Export B1", "", (str(bad),))
    ctl.publish(ctl.src)
    assert ctl.store.calls_of("save_resource") == []
    assert ctl.dialogs.problems[0] == ctl.tr("coll.err_att_bad_path", path="x.exe")


def test_fichier_principal_devenu_illisible(ctl):
    import os

    os.remove(ctl.src.path)
    ctl.publish(ctl.src)
    assert ctl.store.calls_of("save_resource") == [] and ctl.dialogs.problems[0] == ctl.tr("coll.err_main_unreadable")


def test_nouvelle_collection_puis_ajout_preselectionne(ctl):
    ctl.dialogs.next_new = ctl.mod.NewCollectionRequest("Mes brouillons", "", None, False, None, (), ("jlemaire",))
    ctl.store.answers["create_collection"] = [CollOutcome("ok", value=("c9", 1))]
    created = ctl.new_collection(ctl.src)
    assert ctl.store.calls_of("members_set")[0][1:] == (["jlemaire"], "contributor")
    assert ctl.dialogs.preselected == "c9" and created.id == "c9"
    assert ctl.store.calls_of("create_collection")[0] == ("Mes brouillons", "", None, False)


def test_nouvelle_collection_membres_par_paquets_puis_projet_qgis(ctl):
    readers = tuple(f"l{i}" for i in range(25))
    ctl.dialogs.next_new = ctl.mod.NewCollectionRequest("C", "", "p-GOFIBER", True, "Tracé Ixelles", readers, ())
    assert ctl.new_collection() is not None
    assert [len(c[1]) for c in ctl.store.calls_of("members_set")] == [20, 5]
    assert ctl.store.calls_of("set_qgis_project") == [("c9", "Tracé Ixelles")]
    assert ctl.dialogs.opened == [("new",)]          # sans source : pas de dialogue d'ajout


def test_creation_partielle_signalee(ctl):
    ctl.dialogs.next_new = ctl.mod.NewCollectionRequest("C", "", "p-GOFIBER", False, None, ("a",), ("b",))
    ctl.store.answers["members_set"] = [CollOutcome("ok", value=1),
                                        CollOutcome("ineligible", count=1, hint="PRES_NOT_ELIGIBLE")]
    created = ctl.new_collection()
    assert created is not None and created.id == "c9"
    expected = ctl.tr("coll.created_partially", step=ctl.tr("coll.step_readers")) + " " + ctl.tr("coll.err_ineligible", count=1)
    assert ctl.bar.warnings == [expected]
    assert ctl.store.count("read_snapshot") >= 1


def test_nom_de_collection_pris_dialogue_maintenu(ctl):
    ctl.dialogs.next_new = ctl.mod.NewCollectionRequest("C", "", None, False, None, (), ())
    ctl.store.answers["create_collection"] = [CollOutcome("name_taken", hint=sql.HINT_NAME_EXISTS)]
    assert ctl.new_collection() is None
    assert ctl.dialogs.problems == [ctl.tr("coll.err_collection_name_taken")]


def test_modele_du_projet_publie_par_contenu(ctl):
    assert ctl.publish(PublishSource("model", "Contrôle", None, b"<model/>", "project", "controle"))
    req = ctl.store.calls_of("save_resource")[0]
    assert req.content == b"<model/>" and req.kind == "model" and ctl.links.path_of("r1") is None


def test_projets_qgis_lus_a_l_ouverture_de_nouvelle_collection(ctl):
    seen = []
    ctl.controller._qgis_projects = lambda: ("Tracé Ixelles", "Autre")
    original = ctl.dialogs.new

    def new(projets, qgis_projects, search, parent=None):
        seen.append(tuple(qgis_projects))
        return original(projets, qgis_projects, search, parent)

    ctl.dialogs.new = new
    ctl.new_collection()
    assert seen == [("Tracé Ixelles", "Autre")]


REMOTE_FILES = (("script.py", b"x = 1\n"), ("a.svg", b"<svg/>"), ("style/b1.qml", b"<qml/>"))


def test_revue_mettre_a_jour_l_existante_garde_description_et_joints(ctl):
    from constructel_bridge.bridge_collections_store import FetchResult

    ctl.store.answers["save_resource"] = [CollOutcome("name_taken", value=("r7", 3), hint=sql.HINT_NAME_EXISTS),
                                          CollOutcome("ok", value=("r7", 4, "s" * 64))]
    ctl.store.answers["fetch_resource"] = [FetchResult(3, "a" * 64, REMOTE_FILES)]
    ctl.dialogs.conflict_choice = CHOICE_OVERWRITE
    remote = f24.snapshot(collections=[f24.collection_row(id="c1")],
                          resources=[f24.resource_row(id="r7", name="Export B1", is_owner=True, version=3,
                                                      description="desc distante", file_count=2)])
    original = ctl.store.save_resource

    def save(conn, request, log=None):
        out = original(conn, request, log)
        ctl.store.snapshot = remote          # publiée depuis un autre poste
        return out

    ctl.store.save_resource = save
    assert ctl.publish(ctl.src) is True
    retry = ctl.store.calls_of("save_resource")[1]
    assert retry.description == "desc distante"
    assert retry.files == (("a.svg", b"<svg/>"), ("style/b1.qml", b"<qml/>"))


def test_revue_mise_a_jour_sans_lien_garde_les_joints_distants(ctl):
    from constructel_bridge.bridge_collections_store import FetchResult

    ctl.store.snapshot = f24.snapshot(collections=[f24.collection_row(id="c1")],
                                      resources=[f24.resource_row(id="r7", name="Export B1", is_owner=True,
                                                                  version=3, file_count=2)])
    ctl.store.answers["fetch_resource"] = [FetchResult(3, "a" * 64, REMOTE_FILES)]
    ctl.dialogs.next_form = ctl.mod.PublishForm(None, "Export B1", "", ())
    assert ctl.publish(ctl.src) is True
    assert ctl.store.calls_of("save_resource")[0].files == (("a.svg", b"<svg/>"), ("style/b1.qml", b"<qml/>"))


def test_revue_joints_retires_volontairement_non_renvoyes(ctl):
    style = ctl.tmp / "b1.qml"
    style.write_text("<qml/>", encoding="utf-8")
    ctl.links.record(ctl.src.path, "r7", ("b1.qml",))
    ctl.store.snapshot = f24.snapshot(collections=[f24.collection_row(id="c1")],
                                      resources=[f24.resource_row(id="r7", name="Export B1", is_owner=True,
                                                                  version=3, file_count=1)])
    ctl.dialogs.next_form = ctl.mod.PublishForm(None, "Export B1", "", ())
    assert ctl.publish(ctl.src) is True
    assert ctl.dialogs.add_args[0].initial.attachments == (str(style),)
    assert ctl.store.calls_of("save_resource")[0].files == () and ctl.store.count("fetch_resource") == 0


def test_revue_joints_distants_illisibles_rien_n_est_envoye(ctl):
    ctl.store.snapshot = f24.snapshot(collections=[f24.collection_row(id="c1")],
                                      resources=[f24.resource_row(id="r7", name="Export B1", is_owner=True,
                                                                  version=3, file_count=2)])
    ctl.dialogs.next_form = ctl.mod.PublishForm(None, "Export B1", "", ())
    assert ctl.publish(ctl.src) is False
    assert ctl.store.count("save_resource") == 0
    assert ctl.dialogs.problems[0] == ctl.tr("coll.err_remote_unreadable")



# -- PR B, tâche 12 : gérer une collection ----------------------------------------------

def _owner_c1(**kw):
    base = dict(id="c1", name="Outils GoFiber", my_role="owner", owner="moi", version=4, projet_id="p1",
                projet_code="GOFIBER", share_project=False)
    base.update(kw)
    return f24.collection_row(**base)


def test_elargissement_avec_auteurs_etrangers_demande_confirmation(ctl):
    ctl.snapshot_is(collections=[_owner_c1()],
                    items=[f24.item_row(collection_id="c1", resource_owner="jlemaire", resource_owner_display="J. Lemaire")])
    ctl.ask_answer = False
    ctl.manage_save("c1", share_project=True)
    assert ctl.asked[-1][0] == ctl.tr("coll.widen_title")
    assert ctl.asked[-1][1] == ctl.tr("coll.widen_confirm", authors="J. Lemaire")
    assert ctl.store.writes() == []


def test_ordre_des_appels_mise_a_jour_d_abord(ctl):
    ctl.snapshot_is(collections=[_owner_c1()],
                    items=[f24.item_row(collection_id="c1", resource_owner="jlemaire", resource_owner_display="J. Lemaire")])
    ctl.store.answers["members_list"] = [[f24.member("a", "reader")]]
    ctl.ask_answer = True
    ctl.manage_save("c1", name="Outils GoFiber 2", share_project=True, qgis_project="Tracé Ixelles",
                    members=(("z", "contributor"), ("y", "reader")))
    assert [name for name, *_ in ctl.store.writes()] == [
        "update_collection", "set_share_project", "set_qgis_project", "members_remove", "members_set", "members_set"]
    assert ctl.store.calls_of("update_collection")[0][-1] == 4
    assert ctl.store.calls_of("members_remove")[0] == ("c1", ["a"])
    assert ctl.store.calls_of("members_set") == [("c1", ["z"], "contributor"), ("c1", ["y"], "reader")]
    assert ctl.bar.successes[-1] == ctl.tr("coll.saved", name="Outils GoFiber 2")
    assert ctl.dialogs.manage_dialog.reloads == ["c1"]


def test_sans_auteur_etranger_pas_de_confirmation(ctl):
    ctl.snapshot_is(collections=[_owner_c1()], items=[f24.item_row(collection_id="c1", resource_owner="moi")])
    ctl.manage_save("c1", share_project=True)
    assert ctl.asked == [] and [n for n, *_ in ctl.store.writes()] == ["set_share_project"]


def test_rien_a_enregistrer_aucun_appel(ctl):
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.manage_save("c1")
    assert ctl.store.writes() == [] and ctl.asked == []


def test_suppression_confirmee_dit_que_les_ressources_restent(ctl):
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.dialogs.on_manage = lambda d: d.callbacks.delete("c1")
    ctl.ask_answer = False
    ctl.manage("c1")
    assert ctl.asked[-1] == (ctl.tr("coll.delete_title"), ctl.tr("coll.delete_confirm", name="Outils GoFiber"))
    assert ctl.store.writes() == []
    ctl.ask_answer = True
    ctl.manage("c1")
    assert ctl.store.writes() == [("delete_collection", "c1")]
    assert ctl.bar.successes[-1] == ctl.tr("coll.deleted", name="Outils GoFiber")


def test_question_par_defaut_non(ctl, monkeypatch):
    """Sans ``ask`` injecté : QMessageBox.question, bouton par défaut Non."""
    from qgis.PyQt import QtWidgets
    from constructel_bridge_tests.fakes_widgets import _MessageBox

    seen = []

    class Box(_MessageBox):
        @classmethod
        def question(cls, parent, title, text, buttons=None, default=None):
            seen.append(default)
            return cls.StandardButton.No

    monkeypatch.setattr(QtWidgets, "QMessageBox", Box, raising=False)
    ctl.controller._ask = None
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.dialogs.on_manage = lambda d: d.callbacks.delete("c1")
    ctl.manage("c1")
    assert seen == [Box.StandardButton.No] and ctl.store.writes() == []


def test_quitter_confirme(ctl):
    ctl.snapshot_is(collections=[_owner_c1(my_role="contributor", owner="jlemaire")])
    ctl.dialogs.on_manage = lambda d: d.callbacks.leave("c1")
    ctl.manage("c1")
    assert ctl.asked[-1] == (ctl.tr("coll.leave_title"), ctl.tr("coll.leave_confirm", name="Outils GoFiber"))
    assert ctl.store.writes() == [("leave", "c1")]
    assert ctl.bar.successes[-1] == ctl.tr("coll.left", name="Outils GoFiber")


def test_retirer_et_j_ai_vu_sans_confirmation(ctl):
    ctl.snapshot_is(collections=[_owner_c1(my_role="contributor")])

    def play(d):
        d.callbacks.remove_item("c1", "r1")
        d.callbacks.acknowledge("c1", "r2")

    ctl.dialogs.on_manage = play
    ctl.manage("c1")
    assert ctl.asked == [] and ctl.store.writes() == [("item_remove", "c1", "r1"), ("item_acknowledge", "c1", "r2")]
    assert ctl.dialogs.manage_dialog.reloads == ["c1", "c1"]


def test_conflit_de_version_relit_et_signale(ctl):
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.store.answers["update_collection"] = [CollOutcome("conflict", hint="PRES_VERSION_CONFLICT")]
    ctl.manage_save("c1", name="Autre nom", share_project=True)
    assert [n for n, *_ in ctl.store.writes()] == ["update_collection"]      # arrêt au premier refus
    assert ctl.dialogs.manage_dialog.problems == [ctl.tr("coll.err_conflict")]
    assert ctl.dialogs.manage_dialog.reloads == ["c1"] and ctl.store.count("read_snapshot") >= 2
    assert ctl.bar.successes == []


def test_refus_jamais_brut(ctl):
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.store.answers["members_set"] = [CollOutcome("ineligible", hint="PRES_NOT_ELIGIBLE", count=2,
                                                    message="42501 brut")]
    ctl.manage_save("c1", members=(("z", "reader"),))
    assert ctl.dialogs.manage_dialog.problems == [ctl.tr("coll.err_ineligible", count=2)]


def test_aucune_collection_propose_d_en_creer_une(ctl):
    ctl.snapshot_is()
    ctl.ask_answer = False
    assert ctl.manage() is False
    assert ctl.asked[-1] == (ctl.tr("coll.manage_title"), ctl.tr("coll.none_visible_ask"))
    assert ("new",) not in ctl.dialogs.opened
    ctl.ask_answer = True
    ctl.manage()
    assert ("new",) in ctl.dialogs.opened


def test_gardes_de_gestion(ctl):
    ctl.session_view = replace(ctl.session_view, nominative=False)
    assert ctl.manage() is False and ctl.bar.infos == [ctl.tr("coll.nominative_required")]
    ctl.session_view = replace(ctl.session_view, nominative=True, caps=sql.CollectionCaps(True, True, False))
    assert ctl.manage() is False
    assert ctl.store.calls == [] and ctl.dialogs.opened == []


def test_membres_lus_par_db_read_et_none_si_illisibles(ctl):
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.store.answers["members_list"] = [None]
    got = []
    ctl.dialogs.on_manage = lambda d: got.append(d.callbacks.members("c1"))
    ctl.manage("c1")
    assert got == [None]


def test_mettre_a_jour_depuis_le_lien_sinon_choix_de_fichier(ctl, tmp_path):
    ctl.snapshot_is(collections=[_owner_c1(my_role="contributor")],
                    items=[f24.item_row(collection_id="c1", resource_id="r7", is_mine=True)],
                    resources=[f24.resource_row(id="r7", name="Export B1", is_owner=True, version=3,
                                                collection_ids=["c1"])])
    ctl.links.record(ctl.src.path, "r7", ())
    ctl.dialogs.next_form = ctl.mod.PublishForm(None, "Export B1", "", ())
    ctl.dialogs.on_manage = lambda d: d.callbacks.update_resource("r7")
    ctl.manage("c1")
    assert ctl.dialogs.opened[-1] == ("add", "update") and getattr(ctl.dialogs, "picked", 0) == 0
    assert ctl.store.calls_of("save_resource")[0].resource_id == "r7"

    # sans lien : choix d'un fichier (*.py *.model3), mise à jour forcée de r7
    ctl.links.forget("r7")
    other = tmp_path / "autre_nom.py"
    other.write_text(SCRIPT, encoding="utf-8")
    ctl.dialogs.resource_file = str(other)
    ctl.manage("c1")
    assert ctl.dialogs.picked == 1 and ctl.dialogs.opened[-1] == ("add", "update")
    assert ctl.store.calls_of("save_resource")[-1].resource_id == "r7"

    assert ctl.links.path_of("r7") == str(other)          # le fichier choisi devient le lien
    # choix annulé : rien
    ctl.links.forget("r7")
    before = ctl.store.count("save_resource")
    ctl.dialogs.resource_file = None
    ctl.manage("c1")
    assert ctl.store.count("save_resource") == before


def test_mettre_a_jour_type_different_refuse(ctl, tmp_path):
    ctl.snapshot_is(collections=[_owner_c1()],
                    resources=[f24.resource_row(id="r7", name="M", kind="model", is_owner=True)])
    ctl.dialogs.resource_file = str(ctl.src.path)          # un script pour un modèle
    ctl.dialogs.on_manage = lambda d: d.callbacks.update_resource("r7")
    ctl.manage("c1")
    assert ctl.store.count("save_resource") == 0
    assert ctl.dialogs.manage_dialog.problems[-1] == ctl.tr("coll.err_kind_fixed")   # dans le dialogue modal



# -- revue finale PR B ------------------------------------------------------------------

def test_revue_enregistrement_partiel_garde_la_saisie_et_le_dit(ctl):
    """I1 : un refus après des étapes réussies garde la saisie, relit les
    membres et dit que le reste est enregistré."""
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.store.answers["members_set"] = [CollOutcome("ineligible", hint="PRES_NOT_ELIGIBLE", count=1)]
    ctl.manage_save("c1", name="Nouveau nom", members=(("z", "reader"),))
    dialog = ctl.dialogs.manage_dialog
    assert dialog.keeps == [True]
    assert dialog.problems[-1] == ctl.tr("coll.saved_partially") + " " + ctl.tr("coll.err_ineligible", count=1)
    assert ctl.store.count("members_list") == 2 and ctl.bar.successes == []


def test_revue_refus_sans_etape_reussie_garde_la_saisie(ctl):
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.store.answers["set_share_project"] = [CollOutcome("projet_denied", hint="PRES_PROJET_FORBIDDEN")]
    ctl.manage_save("c1", share_project=True)
    assert ctl.dialogs.manage_dialog.keeps == [True]
    assert ctl.dialogs.manage_dialog.problems[-1] == ctl.tr("coll.err_projet_denied")


def test_revue_conflit_recharge_tout(ctl):
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.store.answers["update_collection"] = [CollOutcome("conflict", hint="PRES_VERSION_CONFLICT")]
    ctl.manage_save("c1", name="Autre nom")
    assert ctl.dialogs.manage_dialog.keeps == [False]


def test_revue_actions_sur_ressource_gardent_la_saisie(ctl):
    ctl.snapshot_is(collections=[_owner_c1(my_role="contributor")])

    def play(d):
        d.callbacks.remove_item("c1", "r1")
        d.callbacks.acknowledge("c1", "r2")

    ctl.dialogs.on_manage = play
    ctl.manage("c1")
    assert ctl.dialogs.manage_dialog.keeps == [True, True]


def test_revue_succes_et_erreurs_affiches_dans_le_dialogue(ctl):
    """#8/#9 : le dialogue modal cache la barre : succès et erreurs y sont écrits."""
    ctl.snapshot_is(collections=[_owner_c1()], resources=[f24.resource_row(id="r7", kind="model", is_owner=True)])
    ctl.dialogs.resource_file = str(ctl.src.path)

    def play(d):
        d.callbacks.save("c1", replace(_form_of(_owner_c1()), name="Nouveau"))
        d.callbacks.update_resource("r7")

    ctl.dialogs.on_manage = play
    ctl.manage("c1")
    assert ctl.dialogs.manage_dialog.problems == [ctl.tr("coll.saved", name="Nouveau"), ctl.tr("coll.err_kind_fixed")]


def test_revue_hors_connexion_dans_le_dialogue(ctl):
    ctl.snapshot_is(collections=[_owner_c1()])
    ctl.controller._conn = lambda: None
    ctl.dialogs.on_manage = lambda d: d.callbacks.remove_item("c1", "r1")
    ctl.manage("c1")
    assert ctl.dialogs.manage_dialog.problems == [ctl.tr("coll.offline")]


def test_revue_aucune_collection_question_dediee(ctl):
    ctl.snapshot_is()
    ctl.ask_answer = False
    ctl.manage()
    assert ctl.asked[-1] == (ctl.tr("coll.manage_title"), ctl.tr("coll.none_visible_ask"))


def _form_of(c):
    from constructel_bridge.bridge_collections_model import SettingsForm

    return SettingsForm(c.name, c.description, c.share_project, c.attached_qgis_project, ())


# -- PR C (tâche 16) : actions du dock ---------------------------------------------------------

def _dock_snapshot(ctl, **resource):
    c1 = f24.collection_row(id="c1", name="Outils GoFiber", can_add=True)
    c2 = f24.collection_row(id="c2", name="Mes brouillons", can_add=True)
    c3 = f24.collection_row(id="c3", name="Lue", can_add=False, my_role="reader")
    row = f24.resource_row(id="r1", name="Export B1", collection_ids=["c1"], **resource)
    ctl.snapshot_is(collections=[c1, c2, c3], resources=[row])
    return row


def test_dock_ajouter_a_une_autre_collection_sans_republier(ctl):
    _dock_snapshot(ctl)
    ctl.dialogs.chosen = "c2"
    assert ctl.controller.add_existing("r1") is True
    assert ctl.dialogs.choices == ["c2"]                 # ni c1 (déjà dedans) ni c3 (lecteur)
    assert ctl.store.calls_of("item_add") == [("c2", "r1")] and ctl.store.count("save_resource") == 0
    assert ctl.bar.successes


def test_dock_ajouter_annule_rien_ecrit(ctl):
    _dock_snapshot(ctl)
    ctl.dialogs.chosen = None
    assert ctl.controller.add_existing("r1") is False and ctl.store.count("item_add") == 0


def test_dock_ajouter_refus_traduit(ctl):
    _dock_snapshot(ctl)
    ctl.dialogs.chosen = "c2"
    ctl.store.answers["item_add"] = [CollOutcome(sql.STATUS_NOT_CONTRIBUTOR)]
    assert ctl.controller.add_existing("r1") is False
    assert ctl.bar.warnings == [ctl.mod.outcome_message(CollOutcome(sql.STATUS_NOT_CONTRIBUTOR))]


def test_dock_supprimer_confirme_en_nommant_les_collections(ctl):
    _dock_snapshot(ctl)
    ctl.links.record(str(ctl.tmp / "Export_B1.py"), "r1", [])
    assert ctl.controller.delete_resource("r1") is True
    title, text = ctl.asked[-1]
    assert "Outils GoFiber" in text and "Export B1" in text
    assert ctl.store.calls_of("delete_resource") == ["r1"] and ctl.links.path_of("r1") is None


def test_dock_supprimer_refuse_par_l_utilisateur(ctl):
    _dock_snapshot(ctl)
    ctl.ask_answer = False
    assert ctl.controller.delete_resource("r1") is False and ctl.store.count("delete_resource") == 0


def test_dock_retirer_et_j_ai_vu_sans_message_vide(ctl):
    _dock_snapshot(ctl)
    ctl.controller.remove_item("c1", "r1")
    ctl.controller.acknowledge("c1", "r1")
    assert ctl.store.calls_of("item_remove") == [("c1", "r1")]
    assert ctl.store.calls_of("item_acknowledge") == [("c1", "r1")]
    assert "" not in ctl.bar.warnings


def test_dock_mettre_a_jour_par_le_fichier_lie(ctl):
    row = _dock_snapshot(ctl)
    ctl.links.record(str(ctl.tmp / "Export_B1.py"), "r1", [])
    ctl.controller.update_resource("r1")
    assert ctl.dialogs.opened[-1] == ("add", "update") and getattr(ctl.dialogs, "picked", 0) == 0
    assert row.id == "r1"


def test_dock_publier_un_fichier(ctl):
    ctl.snapshot_is(collections=[f24.collection_row(id="c1", name="Outils GoFiber", can_add=True)])
    ctl.dialogs.resource_file = str(ctl.tmp / "Export_B1.py")
    ctl.controller.publish_file()
    assert ctl.dialogs.opened[-1] == ("add", "add")


def test_dock_actions_login_partage_aucune_ecriture(ctl):
    _dock_snapshot(ctl)
    ctl.session_view = replace(ctl.session_view, nominative=False)
    for call in (lambda: ctl.controller.add_existing("r1"), lambda: ctl.controller.delete_resource("r1"),
                 lambda: ctl.controller.remove_item("c1", "r1"), lambda: ctl.controller.publish_file()):
        call()
    assert ctl.store.writes() == [] and ctl.bar.infos


# -- 2.4.2 : résolution pour le clic droit Processing (dock retiré) ------------------------------

R_MINE = "06290000-0000-4000-8000-000000000611"
R_OTHER = "06290000-0000-4000-8000-000000000612"


def _owned_snapshot(ctl):
    ctl.snapshot_is(
        collections=[f24.collection_row(id="c1", name="Outils GoFiber")],
        items=[f24.item_row(collection_id="c1", resource_id=R_MINE, is_mine=True),
               f24.item_row(collection_id="c1", resource_id=R_OTHER)],
        resources=[f24.resource_row(id=R_MINE, name="Export B1", is_owner=True, collection_ids=["c1"]),
                   f24.resource_row(id=R_OTHER, name="Contrôle", is_owner=False, collection_ids=["c1"])])
    ctl.controller.refresh()


def test_ressource_a_moi_resolue_par_sa_copie_partagee_ou_sa_source(ctl):
    from constructel_bridge.bridge_resources_shared import shared_algorithm_name

    _owned_snapshot(ctl)
    calls = len(ctl.store.calls)
    owned = ctl.controller.owned_resource
    assert owned("constructel", shared_algorithm_name(R_MINE, "export_b1"), None) == R_MINE
    assert owned("constructel", shared_algorithm_name(R_OTHER, "controle"), None) is None   # d'autrui
    assert owned("constructel", "layers_to_atlas", None) is None                             # catalogue
    ctl.links.record(ctl.src.path, R_MINE, [])
    assert owned("script", "exportb1", ctl.src) == R_MINE                                     # source liée
    assert owned("script", "autre", PublishSource("script", "Autre", "/x/autre.py", None, "script", "autre")) is None
    assert len(ctl.store.calls) == calls                                                     # aucune requête


def test_ressource_partagee_visible_pour_gerer(ctl):
    from constructel_bridge.bridge_resources_shared import shared_algorithm_name

    _owned_snapshot(ctl)
    assert ctl.controller.shared_resource(shared_algorithm_name(R_OTHER, "controle")) == R_OTHER
    assert ctl.controller.shared_resource("r" + "0" * 32 + "_x") is None
    assert ctl.controller.shared_resource("export_b1") is None


def test_collection_d_une_ressource_partagee_celle_de_son_groupe_processing(ctl):
    """Revue 2.4.2 : « Gérer les collections Bridge… » depuis un algorithme
    constructel: présélectionne la collection où il est rangé dans Processing
    (première par nom, item opérant ou à moi), sans requête."""
    from constructel_bridge.bridge_resources_shared import shared_algorithm_name

    ctl.snapshot_is(
        collections=[f24.collection_row(id="c2", name="Zeta"), f24.collection_row(id="c1", name="alpha"),
                     f24.collection_row(id="c3", name="Aaa")],
        items=[f24.item_row(collection_id="c2", resource_id=R_OTHER, is_mine=False),
               f24.item_row(collection_id="c1", resource_id=R_OTHER, is_mine=False),
               f24.item_row(collection_id="c3", resource_id=R_OTHER, is_mine=False, operant=False)],
        resources=[f24.resource_row(id=R_OTHER, name="Contrôle", is_owner=False, collection_ids=["c1", "c2", "c3"])])
    ctl.controller.refresh()
    calls = len(ctl.store.calls)
    assert ctl.controller.shared_collection(shared_algorithm_name(R_OTHER, "controle")) == "c1"
    assert ctl.controller.shared_collection("export_b1") is None
    assert ctl.controller.shared_collection("r" + "0" * 32 + "_x") is None
    assert len(ctl.store.calls) == calls


def test_resolution_hors_connexion_ou_sans_instantane(ctl):
    from constructel_bridge.bridge_resources_shared import shared_algorithm_name

    name = shared_algorithm_name(R_MINE, "export_b1")
    assert ctl.controller.owned_resource("constructel", name, None) is None        # pas encore lu
    _owned_snapshot(ctl)
    ctl.session_view = replace(ctl.session_view, connected=False)
    assert ctl.controller.owned_resource("constructel", name, None) is None
    assert ctl.controller.shared_resource(name) is None
