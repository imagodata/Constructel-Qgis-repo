"""Bridge 2.4 (collections, PR A, tâche 8) : menu contextuel de la boîte à
outils Processing, deux mécanismes — Python ``ProviderContextMenuActions``
(QGIS 3.28 à 4.2) et C++ ``registerProviderToolboxContextAction`` (QGIS 4.4+),
choisi par capacité, jamais les deux. Chaque fixture rejoue le protocole du
menu QGIS du mécanisme et pose une action étrangère « Edit Script… »."""
from __future__ import annotations

import importlib
import sys
import types

import pytest

EDIT = "Edit Script…"


class _Provider:
    def __init__(self, pid):
        self._pid = pid

    def id(self):
        return self._pid


class _Alg:
    def __init__(self, pid, name, display=None, source="", to_file=None):
        self._pid, self._name, self._display = pid, name, display or name
        self._source, self._to_file = source, to_file

    def provider(self):
        return _Provider(self._pid)

    def name(self):
        return self._name

    def displayName(self):
        return self._display

    def sourceFilePath(self):
        return self._source

    def toFile(self, path):
        if self._to_file is None:
            return False
        with open(path, "wb") as handle:
            handle.write(self._to_file)
        return True


@pytest.fixture
def th(bp18, monkeypatch):
    monkeypatch.delitem(sys.modules, "constructel_bridge.bridge_toolbox_hooks", raising=False)
    module = importlib.import_module("constructel_bridge.bridge_toolbox_hooks")
    scripts = {}
    script_utils = types.ModuleType("processing.script.ScriptUtils")
    script_utils.findAlgorithmSource = lambda name: scripts.get(name)
    for name in ("processing", "processing.script"):
        monkeypatch.setitem(sys.modules, name, sys.modules.get(name) or types.ModuleType(name))
    monkeypatch.setitem(sys.modules, "processing.script.ScriptUtils", script_utils)
    module.test_scripts = scripts
    algorithms = {}
    from qgis.core import QgsApplication
    monkeypatch.setattr(QgsApplication.processingRegistry(), "algorithmById",
                        lambda alg_id: algorithms.get(alg_id), raising=False)
    module.test_algorithms = algorithms
    yield module
    sys.modules.pop("constructel_bridge.bridge_toolbox_hooks", None)


@pytest.fixture
def toolbox_py(th, monkeypatch):
    """QGIS 3.28 à 4.2 : modules Python processing.gui.*."""
    class ContextAction:
        def __init__(self):
            self.name = None
            self.is_separator = False

        def setData(self, item_data, toolbox):
            self.itemData = item_data
            self.toolbox = toolbox

    class ProviderContextMenuActions:
        actions = []

        @staticmethod
        def registerProviderContextMenuActions(actions):
            ProviderContextMenuActions.actions.extend(actions)

        @staticmethod
        def deregisterProviderContextMenuActions(actions):
            for action in actions:
                ProviderContextMenuActions.actions.remove(action)

    class EditScript(ContextAction):
        def __init__(self):
            super().__init__()
            self.name = EDIT

        def isEnabled(self):
            return self.itemData.provider().id() == "script"

    gui = types.ModuleType("processing.gui")
    ca = types.ModuleType("processing.gui.ContextAction")
    ca.ContextAction = ContextAction
    pa = types.ModuleType("processing.gui.ProviderActions")
    pa.ProviderContextMenuActions = ProviderContextMenuActions
    for name, module in (("processing.gui", gui), ("processing.gui.ContextAction", ca),
                         ("processing.gui.ProviderActions", pa)):
        monkeypatch.setitem(sys.modules, name, module)
    edit = EditScript()
    ProviderContextMenuActions.actions.append(edit)

    def menu_for(pid, name):
        alg = _Alg(pid, name)
        shown = []
        for action in list(ProviderContextMenuActions.actions):
            action.setData(alg, "toolbox")
            if action.isEnabled():
                shown.append(action.name)
        return shown

    def execute(pid, name, label):
        alg = th.test_algorithms.get(f"{pid}:{name}") or _Alg(pid, name)
        for action in ProviderContextMenuActions.actions:
            action.setData(alg, "toolbox")
            if action.isEnabled() and action.name == label:
                action.execute()
                return True
        return False

    return types.SimpleNamespace(menu_for=menu_for, execute=execute, actions=ProviderContextMenuActions.actions,
                                 python_actions_ours=lambda: [a for a in ProviderContextMenuActions.actions
                                                              if a is not edit])


@pytest.fixture
def toolbox_cpp(th, monkeypatch):
    """QGIS 4.4+ : registre C++ des actions contextuelles de la boîte à outils."""
    import qgis.gui as gui

    class QgsProcessingToolboxContextAction:
        def __init__(self, name):
            self._name = name

        def actionName(self):
            return self._name

    class Registry:
        def __init__(self):
            self.entries = []
            self.deregistered = []

        def registerProviderToolboxContextAction(self, key, action):
            self.entries.append((key, action))

        def deregisterProviderToolboxContextActions(self, key):
            self.deregistered.append(key)
            self.entries = [(k, a) for k, a in self.entries if k != key]

        def actions_of(self, key):
            return [a for k, a in self.entries if k == key]

    class EditScript(QgsProcessingToolboxContextAction):
        def isCompatibleWithAlgorithm(self, pid, name):
            return pid == "script"

    registry = Registry()
    registry.registerProviderToolboxContextAction("script", EditScript(EDIT))
    monkeypatch.setattr(gui, "QgsProcessingToolboxContextAction", QgsProcessingToolboxContextAction, raising=False)
    monkeypatch.setattr(gui.QgsGui, "processingGuiRegistry", staticmethod(lambda: registry), raising=False)

    def menu_for(pid, name):
        return [a.actionName() for _k, a in registry.entries if a.isCompatibleWithAlgorithm(pid, name)]

    def execute(pid, name, label):
        context = types.SimpleNamespace(algorithmName=lambda: name, providerId=lambda: pid, parentWidget=lambda: None)
        for _k, action in registry.entries:
            if action.isCompatibleWithAlgorithm(pid, name) and action.actionName() == label:
                action.trigger(context)
                return True
        return False

    return types.SimpleNamespace(menu_for=menu_for, execute=execute, registry=registry)


@pytest.fixture
def handlers(th):
    calls = []

    def make(eligible=lambda *a: True, choice=lambda src: "add", manage=None, **kw):
        return th.ToolboxHandlers(
            eligible=eligible, choice=choice,
            add=kw.get("add", lambda src: calls.append(("add", src))),
            update=kw.get("update", lambda src: calls.append(("update", src))),
            new=kw.get("new", lambda src: calls.append(("new", src))),
            manage=manage, log=lambda m: calls.append(("log", m)), error=lambda m: calls.append(("error", m)),
            owned=kw.get("owned"), shared=kw.get("shared"), delete=kw.get("delete"),
            add_existing=kw.get("add_existing"), shared_collection=kw.get("shared_collection"))

    make.calls = calls
    th.test_scripts["export_b1"] = "/w/scripts/export_b1.py"
    return make


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_quatre_actions_libelles_et_compatibilite(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    hooks = th.ToolboxHooks()
    assert hooks.install(handlers(manage=lambda: None))
    shown = tb.menu_for("script", "export_b1")
    assert shown == [EDIT, th.tr("menu.coll_add"), th.tr("menu.coll_new"), th.tr("menu.coll_manage")]
    assert tb.menu_for("native", "buffer") == []
    assert len(hooks.actions) == 6     # 2.4.2 : + « Supprimer de Bridge… » et « Ajouter à une autre collection… »


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_sans_gestion_trois_entrees(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    th.ToolboxHooks().install(handlers())
    assert tb.menu_for("script", "export_b1") == [EDIT, th.tr("menu.coll_add"), th.tr("menu.coll_new")]


def test_mise_a_jour_a_la_place_de_l_ajout(toolbox_cpp, handlers, th):
    th.ToolboxHooks().install(handlers(choice=lambda src: "update"))
    assert th.tr("menu.coll_update") in toolbox_cpp.menu_for("script", "export_b1")
    assert th.tr("menu.coll_add") not in toolbox_cpp.menu_for("script", "export_b1")


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_desinstaller_ne_touche_pas_aux_actions_de_qgis(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    hooks = th.ToolboxHooks()
    hooks.install(handlers())
    hooks.uninstall()
    assert tb.menu_for("script", "export_b1") == [EDIT]
    assert hooks.actions == []
    if fixture == "toolbox_cpp":
        assert tb.registry.deregistered == [th.ACTION_KEY]
    hooks.uninstall()                                    # deux fois : sans erreur


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_installer_deux_fois_quatre_actions(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    hooks = th.ToolboxHooks()
    hooks.install(handlers())
    hooks.install(handlers())
    if fixture == "toolbox_cpp":
        assert len(tb.registry.actions_of(th.ACTION_KEY)) == len(th.SPECS) == 6
    else:
        assert len(tb.python_actions_ours()) == len(th.SPECS) == 6


def test_44_avec_ancienne_classe_python_encore_importable(toolbox_cpp, toolbox_py, handlers, th):
    assert th.mechanism() == "cpp"
    th.ToolboxHooks().install(handlers())
    assert toolbox_py.python_actions_ours() == []
    assert len(toolbox_cpp.registry.actions_of(th.ACTION_KEY)) == len(th.SPECS)


def test_328_mecanisme_python(toolbox_py, th):
    assert th.mechanism() == "python"


def test_indisponible_aucune_entree(toolbox_py, handlers, th):
    th.ToolboxHooks().install(handlers(eligible=lambda *a: False))
    assert toolbox_py.menu_for("script", "export_b1") == [EDIT]


def test_exception_dans_l_eligibilite_n_ouvre_pas_le_menu_casse(toolbox_cpp, handlers, th):
    made = handlers(eligible=lambda *a: 1 / 0)
    th.ToolboxHooks().install(made)
    assert toolbox_cpp.menu_for("script", "export_b1") == [EDIT]
    assert any(c[0] == "log" for c in handlers.calls)


def test_eligibilite_recoit_le_chemin_du_script(toolbox_py, handlers, th):
    seen = []
    th.ToolboxHooks().install(handlers(eligible=lambda *a: seen.append(a) or True))
    toolbox_py.menu_for("script", "export_b1")
    assert ("script", "export_b1", "/w/scripts/export_b1.py") in seen


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_declenchement_script_modele_et_modele_du_projet(fixture, request, handlers, th, tmp_path):
    tb = request.getfixturevalue(fixture)
    script = tmp_path / "export_b1.py"
    script.write_text("from qgis.core import QgsProcessingAlgorithm\nclass A(QgsProcessingAlgorithm): pass\n",
                      encoding="utf-8")
    th.test_scripts["export_b1"] = str(script)
    th.test_algorithms["script:export_b1"] = _Alg("script", "export_b1", "Export B1")
    model = tmp_path / "controle.model3"
    model.write_bytes(b"<!DOCTYPE model>")
    th.test_algorithms["model:controle"] = _Alg("model", "controle", "Contrôle", source=str(model))
    th.test_algorithms["project:tri"] = _Alg("project", "tri", "Tri", to_file=b"<!DOCTYPE model><m/>")
    th.ToolboxHooks().install(handlers())
    for pid, name in (("script", "export_b1"), ("model", "controle"), ("project", "tri")):
        assert tb.execute(pid, name, th.tr("menu.coll_add")), (pid, name)
    sources = [c[1] for c in handlers.calls if c[0] == "add"]
    assert [(s.kind, s.display_name, s.path) for s in sources] == [
        ("script", "Export B1", str(script)), ("model", "Contrôle", str(model)), ("model", "Tri", None)]
    assert sources[2].content == b"<!DOCTYPE model><m/>" and sources[2].provider_id == "project"
    assert tb.execute("script", "export_b1", th.tr("menu.coll_new"))
    assert handlers.calls[-1][0] == "new" and handlers.calls[-1][1].path == str(script)


def test_declenchement_source_illisible_message(toolbox_cpp, handlers, th, tmp_path):
    th.test_scripts["export_b1"] = str(tmp_path / "absent.py")
    th.ToolboxHooks().install(handlers())
    assert toolbox_cpp.execute("script", "export_b1", th.tr("menu.coll_add"))
    assert ("error", th.tr("coll.err_source_unreadable")) in handlers.calls
    assert not any(c[0] == "add" for c in handlers.calls)


def test_exception_au_declenchement_journal_et_barre(toolbox_cpp, handlers, th, tmp_path):
    script = tmp_path / "export_b1.py"
    script.write_text("from qgis.core import QgsProcessingAlgorithm\nclass A(QgsProcessingAlgorithm): pass\n",
                      encoding="utf-8")
    th.test_scripts["export_b1"] = str(script)

    def boom(src):
        raise RuntimeError("panne")

    th.ToolboxHooks().install(handlers(add=boom))
    toolbox_cpp.execute("script", "export_b1", th.tr("menu.coll_add"))
    assert ("error", th.tr("coll.err_unexpected")) in handlers.calls
    assert any(c[0] == "log" and "panne" in c[1] for c in handlers.calls)


def test_aucun_mecanisme_journalise(th, handlers, monkeypatch):
    for name in ("processing.gui", "processing.gui.ContextAction", "processing.gui.ProviderActions"):
        monkeypatch.setitem(sys.modules, name, None)
    assert th.mechanism() is None
    made = handlers()
    assert th.ToolboxHooks().install(made) is False
    assert any(c[0] == "log" for c in handlers.calls)


def test_revue_script_derive_charge_par_qgis_publiable(toolbox_cpp, handlers, th, tmp_path):
    script = tmp_path / "derive.py"
    script.write_text("from monpaquet import BaseMaison\nclass A(BaseMaison): pass\n", encoding="utf-8")
    th.test_scripts["derive"] = str(script)
    th.ToolboxHooks().install(handlers())
    assert toolbox_cpp.execute("script", "derive", th.tr("menu.coll_add"))
    assert [c[1].path for c in handlers.calls if c[0] == "add"] == [str(script)]


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_gerer_appelle_le_controleur_sans_lire_la_source(fixture, request, handlers, th):
    """PR B : « Gérer les collections Bridge… » ouvre la gestion (aucune
    source construite, aucun fichier lu)."""
    tb = request.getfixturevalue(fixture)
    opened = []
    th.ToolboxHooks().install(handlers(manage=lambda: opened.append("manage")))
    assert tb.execute("script", "export_b1", th.tr("menu.coll_manage"))
    assert opened == ["manage"] and handlers.calls == []


# -- 2.4.2 : « Supprimer de Bridge… » et gestion depuis une ressource partagée (dock retiré) ---

SHARED_NAME = "r06290000000040008000000000000601_export_b1"
SHARED_ID = "06290000-0000-4000-8000-000000000601"


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_supprimer_de_bridge_sur_ma_source_publiee(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    deleted, asked = [], []

    def owned(pid, name, source):
        asked.append((pid, name, source.path if source is not None else None))
        return SHARED_ID if pid == "script" and name == "export_b1" else None

    th.ToolboxHooks().install(handlers(choice=lambda src: "update", owned=owned, delete=deleted.append))
    assert tb.menu_for("script", "export_b1") == [EDIT, th.tr("menu.coll_update"), th.tr("menu.coll_new"),
                                                  th.tr("menu.coll_delete")]
    assert asked[0] == ("script", "export_b1", "/w/scripts/export_b1.py")   # source légère, sans lecture
    assert tb.execute("script", "export_b1", th.tr("menu.coll_delete"))
    assert deleted == [SHARED_ID]


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_supprimer_et_gerer_sur_une_ressource_partagee(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    deleted, opened = [], []
    th.ToolboxHooks().install(handlers(
        manage=lambda: opened.append("manage"), delete=deleted.append,
        owned=lambda pid, name, source: SHARED_ID if (pid, name, source) == ("constructel", SHARED_NAME, None) else None,
        shared=lambda name: SHARED_ID if name == SHARED_NAME else None))
    assert tb.menu_for("constructel", SHARED_NAME) == [th.tr("menu.coll_manage"), th.tr("menu.coll_delete")]
    assert tb.menu_for("constructel", "layers_to_atlas") == []           # catalogue : rien
    assert tb.execute("constructel", SHARED_NAME, th.tr("menu.coll_delete"))
    assert tb.execute("constructel", SHARED_NAME, th.tr("menu.coll_manage"))
    assert deleted == [SHARED_ID] and opened == ["manage"]


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_ressource_d_autrui_ni_suppression_ni_ajout(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    th.ToolboxHooks().install(handlers(manage=lambda: None, delete=lambda rid: None,
                                       owned=lambda *a: None, shared=lambda name: SHARED_ID))
    assert tb.menu_for("constructel", SHARED_NAME) == [th.tr("menu.coll_manage")]


def test_suppression_sans_gestionnaire_masquee(toolbox_cpp, handlers, th):
    th.ToolboxHooks().install(handlers(choice=lambda src: "update"))
    assert th.tr("menu.coll_delete") not in toolbox_cpp.menu_for("script", "export_b1")


def test_resolution_en_echec_masque_l_entree_sans_casser_le_menu(toolbox_cpp, handlers, th):
    def broken(*_args):
        raise RuntimeError("instantané illisible")

    th.ToolboxHooks().install(handlers(owned=broken, delete=lambda rid: None))
    assert toolbox_cpp.menu_for("script", "export_b1") == [EDIT, th.tr("menu.coll_add"), th.tr("menu.coll_new")]
    assert any("instantané illisible" in c[1] for c in handlers.calls if c[0] == "log")


# -- 2.4.2 (revue) : « Ajouter à une autre collection Bridge… » sur MA ressource partagée ------

@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_ajouter_a_une_autre_collection_sur_ma_ressource_partagee(fixture, request, handlers, th):
    """Le dock appelait add_existing (aucune nouvelle version, rien à
    réapprouver) ; sans dock, l'entrée passe au clic droit Processing."""
    tb = request.getfixturevalue(fixture)
    added = []
    th.ToolboxHooks().install(handlers(
        manage=lambda: None, delete=lambda rid: None, add_existing=added.append,
        owned=lambda pid, name, source: SHARED_ID if (pid, name) == ("constructel", SHARED_NAME) else None,
        shared=lambda name: SHARED_ID if name == SHARED_NAME else None))
    assert tb.menu_for("constructel", SHARED_NAME) == [th.tr("menu.coll_add_other"), th.tr("menu.coll_manage"),
                                                       th.tr("menu.coll_delete")]
    assert tb.execute("constructel", SHARED_NAME, th.tr("menu.coll_add_other"))
    assert added == [SHARED_ID]


@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_ajouter_a_une_autre_collection_ni_chez_autrui_ni_sur_une_source(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    th.ToolboxHooks().install(handlers(
        choice=lambda src: "update", add_existing=lambda rid: None, owned=lambda pid, name, source: (
            SHARED_ID if pid == "script" else None),
        shared=lambda name: SHARED_ID))
    assert th.tr("menu.coll_add_other") not in tb.menu_for("constructel", SHARED_NAME)   # ressource d'autrui
    assert th.tr("menu.coll_add_other") not in tb.menu_for("script", "export_b1")        # source : « Mettre à jour »


def test_ajouter_a_une_autre_collection_sans_gestionnaire_masquee(toolbox_cpp, handlers, th):
    th.ToolboxHooks().install(handlers(owned=lambda *a: SHARED_ID, shared=lambda name: SHARED_ID))
    assert th.tr("menu.coll_add_other") not in toolbox_cpp.menu_for("constructel", SHARED_NAME)


# -- 2.4.2 (revue) : « Gérer » depuis une ressource partagée présélectionne sa collection -------

@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_gerer_depuis_une_ressource_partagee_preselectionne_sa_collection(fixture, request, handlers, th):
    tb = request.getfixturevalue(fixture)
    opened = []
    th.ToolboxHooks().install(handlers(
        manage=lambda collection_id=None: opened.append(collection_id),
        shared=lambda name: SHARED_ID if name == SHARED_NAME else None,
        shared_collection=lambda name: "c1" if name == SHARED_NAME else None))
    assert tb.execute("constructel", SHARED_NAME, th.tr("menu.coll_manage"))
    assert tb.execute("script", "export_b1", th.tr("menu.coll_manage"))
    assert opened == ["c1", None]
