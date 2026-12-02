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
        bar=FakeBar(), logs=[])
    dialogs = FakeDialogs(mod)
    controller = mod.CollectionsController(
        conn=lambda: object(), db_read=lambda read, default=None: read(object()),
        session=lambda: holder.session_view, profile_dir=str(tmp_path / "profil"), parent=lambda: None,
        bar=lambda: holder.bar, log=holder.logs.append, dialogs=dialogs, store=store,
        search=lambda *a: [])
    holder.controller, holder.store, holder.dialogs, holder.mod = controller, store, dialogs, mod
    holder.src = PublishSource("script", "Export B1", str(script), None, "script", "exportb1")
    holder.tmp = tmp_path
    holder.tr = mod.tr
    holder.publish = controller.publish
    holder.new_collection = controller.new_collection
    holder.links = controller.links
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
