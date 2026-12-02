"""Bridge 2.4 (collections, PR A, tâche 9) : menu contextuel de l'Explorateur
QGIS sur les fichiers .py (qui définissent un algorithme Processing) et
.model3 — jamais importés, jamais lus au-delà d'1 Mo."""
from __future__ import annotations

import importlib
import sys
import types

import pytest

SCRIPT = "from qgis.core import QgsProcessingAlgorithm\nclass A(QgsProcessingAlgorithm): pass\n"


class _Signal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, *args):
        for slot in self.slots:
            slot(*args)


class _Action:
    def __init__(self, text):
        self.text = text
        self.triggered = _Signal()


class FakeMenu:
    def __init__(self):
        self.entries = []

    def addSeparator(self):
        self.entries.append(_Action(""))

    def addAction(self, text):
        action = _Action(text)
        self.entries.append(action)
        return action

    def texts(self):
        return [a.text for a in self.entries]

    def trigger(self, text):
        next(a for a in self.entries if a.text == text).triggered.emit(False)


class FakeItem:
    def __init__(self, path):
        self._path = str(path)

    def path(self):
        return self._path


@pytest.fixture
def bh(bp18, monkeypatch):
    monkeypatch.delitem(sys.modules, "constructel_bridge.bridge_browser_hooks", raising=False)
    module = importlib.import_module("constructel_bridge.bridge_browser_hooks")
    yield module
    sys.modules.pop("constructel_bridge.bridge_browser_hooks", None)


@pytest.fixture
def handlers(bp18):
    from constructel_bridge.bridge_toolbox_hooks import ToolboxHandlers

    calls = []

    def make(eligible=lambda *a: True, choice=lambda src: "add", manage=None, add=None):
        return ToolboxHandlers(
            eligible=eligible, choice=choice,
            add=add or (lambda src: calls.append(("add", src))), update=lambda src: calls.append(("update", src)),
            new=lambda src: calls.append(("new", src)), manage=manage,
            log=lambda m: calls.append(("log", m)), error=lambda m: calls.append(("error", m)))

    make.calls = calls
    return make


@pytest.fixture
def browser(bh, handlers, tmp_path):
    state = types.SimpleNamespace(handlers=handlers())

    def populate(path, selected=None, made=None):
        provider = bh.make_provider(made or state.handlers, str(tmp_path / "profil"))
        menu = FakeMenu()
        item = FakeItem(path)
        provider.populateContextMenu(item, menu, selected if selected is not None else [item], None)
        return menu

    state.populate = populate
    return state


def write_script(path, text=SCRIPT):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_nom_du_fournisseur(bh, handlers, tmp_path):
    assert bh.make_provider(handlers(), str(tmp_path)).name() == "constructel_bridge_collections"


def test_py_avec_algorithme_trois_entrees(browser, bh, tmp_path):
    menu = browser.populate(write_script(tmp_path / "export.py"))
    assert menu.texts() == ["", bh.tr("menu.coll_add"), bh.tr("menu.coll_new")]


def test_modele_et_mise_a_jour(browser, bh, handlers, tmp_path):
    model = tmp_path / "controle.model3"
    model.write_bytes(b"<!DOCTYPE model>")
    menu = browser.populate(model, made=handlers(choice=lambda src: "update", manage=lambda: None))
    assert menu.texts() == ["", bh.tr("menu.coll_update"), bh.tr("menu.coll_new"), bh.tr("menu.coll_manage")]


def test_py_sans_algorithme_ni_modele_rien(browser, tmp_path):
    assert browser.populate(write_script(tmp_path / "x.py", "print('x')")).texts() == []
    assert browser.populate(write_script(tmp_path / "x.txt", SCRIPT)).texts() == []
    (tmp_path / "dossier").mkdir()
    assert browser.populate(tmp_path / "dossier").texts() == []
    big = tmp_path / "gros.py"
    big.write_bytes(b"#" * (1048576 + 1))
    assert browser.populate(big).texts() == []


def test_script_jamais_importe(browser, tmp_path):
    sentinel = tmp_path / "importe"
    path = write_script(tmp_path / "piege.py", f"open({str(sentinel)!r}, 'w').close()\n" + SCRIPT)
    assert browser.populate(path).texts()
    assert not sentinel.exists()


def test_copie_locale_du_bridge_exclue(browser, tmp_path):
    path = write_script(tmp_path / "profil" / "constructel_bridge" / "resources" / "shared" / "r1" / "abc" / "script.py")
    assert browser.populate(path).texts() == []
    rs = write_script(tmp_path / "profil" / "resource_sharing" / "collections" / "c" / "x.py")
    assert browser.populate(rs).texts() == []


def test_selection_multiple_rien(browser, tmp_path):
    path = write_script(tmp_path / "export.py")
    assert browser.populate(path, selected=[FakeItem(path), FakeItem(tmp_path / "b.py")]).texts() == []


def test_indisponible_rien(browser, handlers, tmp_path):
    seen = []
    made = handlers(eligible=lambda *a: seen.append(a) or False)
    path = write_script(tmp_path / "export.py")
    assert browser.populate(path, made=made).texts() == []
    assert seen == [("script", "export", str(path))]


def test_exception_menu_laisse_tel_quel(browser, handlers, tmp_path):
    made = handlers(eligible=lambda *a: 1 / 0)
    assert browser.populate(write_script(tmp_path / "export.py"), made=made).texts() == []
    assert any(c[0] == "log" for c in handlers.calls)


def test_declencher_appelle_publish_avec_la_source(browser, bh, handlers, tmp_path):
    path = write_script(tmp_path / "export.py")
    menu = browser.populate(path)
    menu.trigger(bh.tr("menu.coll_add"))
    menu.trigger(bh.tr("menu.coll_new"))
    kinds = [(c[0], c[1].kind, c[1].path) for c in handlers.calls if c[0] in ("add", "new")]
    assert kinds == [("add", "script", str(path)), ("new", "script", str(path))]


def test_declenchement_en_echec_message(browser, bh, handlers, tmp_path):
    def boom(src):
        raise RuntimeError("panne")

    menu = browser.populate(write_script(tmp_path / "export.py"), made=handlers(add=boom))
    menu.trigger(bh.tr("menu.coll_add"))
    assert ("error", bh.tr("coll.err_unexpected")) in handlers.calls


def test_explorateur_installe_une_fois(bh, handlers, tmp_path):
    from qgis.gui import QgsGui

    registry = QgsGui.dataItemGuiProviderRegistry()
    registry.providers = []
    hooks = bh.BrowserHooks()
    assert hooks.install(handlers(), str(tmp_path))
    hooks.install(handlers(), str(tmp_path))
    assert len(registry.providers) == 1
    hooks.uninstall()
    assert registry.providers == []
    hooks.uninstall()


def test_revue_indisponible_aucune_lecture(browser, bh, handlers, tmp_path, monkeypatch):
    reads = []
    real = bh.source_from_file
    monkeypatch.setattr(bh, "source_from_file", lambda p, **k: reads.append(p) or real(p, **k))
    path = write_script(tmp_path / "export.py")
    assert browser.populate(path, made=handlers(eligible=lambda *a: False)).texts() == []
    assert reads == []


def test_revue_analyse_mise_en_cache_par_taille_et_date(browser, bh, tmp_path, monkeypatch):
    reads = []
    real = bh.source_from_file
    monkeypatch.setattr(bh, "source_from_file", lambda p, **k: reads.append(p) or real(p, **k))
    bh._CACHE.clear()
    path = write_script(tmp_path / "export.py")
    assert browser.populate(path).texts() and browser.populate(path).texts()
    assert len(reads) == 1
    write_script(path, SCRIPT + "\n# modifié, plus long\n")
    assert browser.populate(path).texts() and len(reads) == 2


def test_gerer_depuis_l_explorateur(browser, bh, handlers, tmp_path):
    """PR B : « Gérer les collections Bridge… » appelle le contrôleur."""
    opened = []
    menu = browser.populate(write_script(tmp_path / "export.py"), made=handlers(manage=lambda: opened.append(1)))
    menu.trigger(bh.tr("menu.coll_manage"))
    assert opened == [1] and handlers.calls == []
