"""Bridge 2.4.2 : dock « Ressources Constructel » retiré (décision de Simon du
07/12 : doublon avec la boîte à outils Processing).

Ce que seul le dock offrait garde un point d'entrée, sans nouveau panneau :

- dialogues de confiance et Détails (``bridge_resources_trust``), testés ici
  sur les doublures (le rendu Qt réel est dans smoke_real_qt.py) ;
- annonce non bloquante des scripts à approuver (bouton « Examiner… ») et de
  la visibilité élargie (« Gérer les collections Bridge… »), une fois par état ;
- états des ressources au journal ; état de la lecture en tête du sous-menu ;
- doublon chez l'auteur : la copie partagée de MA ressource n'est pas chargée
  quand sa source liée est déjà dans un dossier de scripts de Processing.
"""
from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path

import pytest

from constructel_bridge import bridge_resources_model as rm
from constructel_bridge import bridge_resources_publish as pub
from constructel_bridge import bridge_resources_shared as sh
from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.fakes_widgets import (
    _Button,
    _ButtonBox,
    _CheckBox,
    _Combo,
    _Completer,
    _Dialog,
    _Edit,
    _GroupBox,
    _Item,
    _ItemTree,
    _Label,
    _Layout,
    _ListWidget,
    _Menu,
    _PlainText,
    _StringModel,
    _Timer,
    _ToolButton,
    _W,
)
from constructel_bridge_tests.test_bridge23_resources_wiring import MessageBar, res  # noqa: F401 -- fixture
from constructel_bridge_tests.test_bridge24_resources_sync import R1, R2, make_ctl, rrow, snap

PLUGIN_DIR = Path(__file__).resolve().parents[1] / "constructel_bridge"
MODULE = "constructel_bridge.bridge_resources_trust"


# -- dialogues (doublures) ----------------------------------------------------------------------

@pytest.fixture
def trust(bp18, monkeypatch):
    from qgis.PyQt import QtCore, QtWidgets

    # bridge_qgis_dialogs (fitted_size, style_dialog) s'importe sur les mêmes doublures
    for name, fake in (("QPushButton", _Button), ("QComboBox", _Combo), ("QCompleter", _Completer),
                       ("QGroupBox", _GroupBox), ("QRadioButton", _CheckBox), ("QCheckBox", _CheckBox),
                       ("QLabel", _Label), ("QVBoxLayout", _Layout), ("QHBoxLayout", _Layout),
                       ("QFormLayout", _Layout), ("QPlainTextEdit", _PlainText), ("QListWidget", _ListWidget),
                       ("QDialog", _Dialog), ("QDialogButtonBox", _ButtonBox), ("QWidget", _W),
                       ("QToolButton", _ToolButton), ("QMenu", _Menu), ("QLineEdit", _Edit),
                       ("QTreeWidget", _ItemTree), ("QTreeWidgetItem", _Item)):
        monkeypatch.setattr(QtWidgets, name, fake, raising=False)
    monkeypatch.setattr(QtCore, "QTimer", _Timer, raising=False)
    monkeypatch.setattr(QtCore, "QStringListModel", _StringModel, raising=False)
    for name in ("bridge_people_picker", "bridge_qgis_dialogs"):
        monkeypatch.delitem(sys.modules, f"constructel_bridge.{name}", raising=False)
    monkeypatch.delitem(sys.modules, MODULE, raising=False)
    module = importlib.import_module(MODULE)
    yield module
    for name in (MODULE, "constructel_bridge.bridge_people_picker", "constructel_bridge.bridge_qgis_dialogs"):
        sys.modules.pop(name, None)


def row(source_id="layers_to_atlas", name="Layers to Atlas", state="ok", reason="", kept="", path="",
        required_qgis="", duplicate_of=()):
    return rm.ResourceRow(key=f"catalogue:{source_id}", kind="script", name=name, detail="1.2.0", state=state,
                          reason=reason, kept_version=kept, duplicate_of=tuple(duplicate_of),
                          algorithm_ids=("constructel:layers_to_atlas",), algorithm_names=("Layers to Atlas",),
                          description="", source_id=source_id, sha256="a" * 64, path=path,
                          required_qgis=required_qgis)


def write_copy(tmp_path):
    (tmp_path / "processing").mkdir()
    (tmp_path / "processing/a.py").write_text("class A:\n    pass\n", encoding="utf-8")
    (tmp_path / "README.txt").write_text("lisez-moi", encoding="utf-8")
    (tmp_path / "svg").mkdir()
    (tmp_path / "svg/logo.png").write_bytes(b"\x89PNG\0\0")
    return row(path=str(tmp_path))


def test_dock_retire_du_paquet():
    assert not (PLUGIN_DIR / "bridge_resources_dock.py").exists()
    for path in PLUGIN_DIR.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "bridge_resources_dock" not in text and "QDockWidget" not in text, path.name


def test_details_lecture_seule_et_borne_1366x768(trust, tmp_path):
    dialog = trust.ResourceDetailsDialog(None, write_copy(tmp_path))
    assert dialog._code.isReadOnly() and "class A" in dialog._code.toPlainText()
    assert dialog.objectName() == "bridgeHome" and dialog.size[0] <= 1366 and dialog.size[1] <= 768
    assert dialog.title == trust.tr("res.details_title", name="Layers to Atlas")
    assert dialog._files.rows == ["README.txt", "processing/a.py", "svg/logo.png"]
    assert dialog._files.currentRow() == 1


def test_details_change_de_fichier_et_binaire(trust, tmp_path):
    dialog = trust.ResourceDetailsDialog(None, write_copy(tmp_path))
    dialog._files.setCurrentRow(0)
    assert dialog._code.toPlainText() == "lisez-moi"
    dialog._files.setCurrentRow(2)
    assert dialog._code.toPlainText() == trust.tr("res.details_binary")


def test_details_sans_copie_locale(trust):
    dialog = trust.ResourceDetailsDialog(None, row(path=""))
    assert dialog._files.rows == [] and dialog._code.toPlainText() == ""


def test_details_fichier_tronque_a_2_mio(trust, tmp_path, monkeypatch):
    monkeypatch.setattr(trust, "MAX_SHOWN_BYTES", 10)
    (tmp_path / "processing").mkdir()
    (tmp_path / "processing/a.py").write_text("x" * 50, encoding="utf-8")
    dialog = trust.ResourceDetailsDialog(None, row(path=str(tmp_path)))
    assert dialog._code.toPlainText().startswith("x" * 10) and "x" * 11 not in dialog._code.toPlainText()


# -- libellés d'état (journal) ------------------------------------------------------------------

@pytest.mark.parametrize("state, reason, key", [
    ("ok", "", "res.state_ok"),
    ("kept_previous", "hash", "res.state_kept_hash"),
    ("kept_previous", "download", "res.state_kept_download"),
    ("unavailable", "hash", "res.state_unavailable_hash"),
    ("unavailable", "altered", "res.state_unavailable_altered"),
    ("unavailable", "load_error", "res.state_load_error"),
    ("unavailable", "offline_missing", "res.state_offline_missing"),
    ("unavailable", "download", "res.state_unavailable_download"),
    ("unavailable", "too_large", "res.state_unavailable_download"),
])
def test_libelles_d_etat(res, state, reason, key):  # noqa: F811
    assert res.state_label(row(state=state, reason=reason, kept="1.0")) == res.tr(key, version="1.0")


def test_libelle_hors_plage_qgis(res):  # noqa: F811
    r = row(state="unavailable", reason="qgis_version", required_qgis="3.44 – 4.99")
    assert res.state_label(r) == res.tr("res.state_qgis_version", version="3.44 – 4.99")


# -- annonces non bloquantes --------------------------------------------------------------------

class _BarItem:
    def __init__(self, title, text):
        self.title, self.text, self.widgets = title, text, []

    def layout(self):
        return self

    def addWidget(self, widget):
        self.widgets.append(widget)


class WidgetBar(MessageBar):
    """Barre de messages de QGIS : ``createMessage`` + ``pushWidget``."""

    def __init__(self):
        super().__init__()
        self.pushed, self.popped = [], []

    def createMessage(self, title, text):
        return _BarItem(title, text)

    def pushWidget(self, item, level, duration=0):
        self.pushed.append((item, level, duration))

    def popWidget(self, item):
        self.popped.append(item)


class FakeTrustDialog:
    def __init__(self, owner, args):
        self.owner, self.args = owner, args

    def exec(self):
        self.owner.trust_dialogs.append(self.args[1].resource_id)
        return 1 if self.owner.trust_answer else 0


@pytest.fixture
def ctl(res, tmp_path, monkeypatch):  # noqa: F811
    from qgis.core import QgsSettings

    for key in [k for k in QgsSettings._store if k.startswith(sh.TRUST_PREFIX)]:
        QgsSettings._store.pop(key)
    controller = make_ctl(res, tmp_path, monkeypatch)
    controller._iface.bar = WidgetBar()
    controller.logs = []
    controller._log = controller.logs.append
    controller.trust_dialogs = []
    controller.trust_answer = False
    controller._make_trust_dialog = lambda *args: FakeTrustDialog(controller, args)
    yield controller
    controller.unload()
    for key in [k for k in QgsSettings._store if k.startswith(sh.TRUST_PREFIX)]:
        QgsSettings._store.pop(key)


def sync(ctl, *resources, collections=None):
    ctl.collections.snapshots = [snap(*resources) if collections is None else snap(*resources,
                                                                                   collections=collections)]
    ctl.clock.t += 120
    ctl.request_sync("refresh")


def notices(ctl):
    return [item.text for item, _level, _duration in ctl._iface.bar.pushed]


def test_script_a_approuver_annonce_une_fois_par_version(ctl):
    sync(ctl, rrow(R2, mine=False))
    assert notices(ctl) == [ctl_tr("res.pending_notice", count=1)]
    item, level, duration = ctl._iface.bar.pushed[0]
    (button,) = item.widgets
    assert button.text() == ctl_tr("res.review_button") and duration == 0
    sync(ctl, rrow(R2, mine=False))                        # même version : pas de nouvelle annonce
    assert len(notices(ctl)) == 1
    sync(ctl, rrow(R2, version=2, mine=False))             # nouvelle version : de nouveau à approuver
    assert len(notices(ctl)) == 2


def test_examiner_ouvre_la_confiance_puis_charge(ctl):
    sync(ctl, rrow(R2, mine=False))
    assert ctl._provider.algorithms() == []
    ctl.trust_answer = True
    item = ctl._iface.bar.pushed[0][0]
    item.widgets[0].clicked.emit()
    assert ctl.trust_dialogs == [R2] and ctl._iface.bar.popped == [item]
    assert [a.name() for a in ctl._provider.algorithms()] == [sh.shared_algorithm_name(R2, "controle")]
    assert ctl._iface.bar.successes == [("Constructel Bridge", ctl_tr("res.review_done", count=1))]


def test_annuler_passe_au_suivant_sans_rien_charger(ctl):
    sync(ctl, rrow(R1, mine=False), rrow(R2, mine=False))
    assert notices(ctl) == [ctl_tr("res.pending_notice", count=2)]
    assert ctl._menu_actions["review"].text == ctl_tr("res.menu_review_count", count=2)
    ctl._menu_actions["review"].triggered.emit(False)
    assert sorted(ctl.trust_dialogs) == sorted([R1, R2]) and ctl._provider.algorithms() == []
    assert ctl._menu_actions["review"].isEnabled()


def test_barre_sans_create_message_message_simple(ctl):
    ctl._iface.bar = MessageBar()
    sync(ctl, rrow(R2, mine=False))
    assert ctl._iface.bar.infos == [("Constructel Bridge", ctl_tr("res.pending_notice", count=1))]


def test_visibilite_elargie_annoncee_avec_la_gestion(ctl):
    c1 = f24.collection_row(id="c1", name="Outils GoFiber", my_role="contributor")
    mine = rrow(R1)
    ctl.collections.snapshots = [f24.snapshot(collections=[c1], resources=[mine], items=[
        f24.item_row(collection_id="c1", resource_id=R1, is_mine=True, widened=True)])]
    ctl.request_sync("connect")
    assert notices(ctl) == [ctl_tr("res.widened_notice", count=1)]
    item = ctl._iface.bar.pushed[0][0]
    assert item.widgets[0].text() == ctl_tr("menu.coll_manage")
    item.widgets[0].clicked.emit()
    assert ctl.collections.calls == [("manage", "c1")]
    ctl.collections.snapshots = [ctl.collections.snapshot]
    ctl.clock.t += 120
    ctl.request_sync("refresh")
    assert len(notices(ctl)) == 1                          # même état : annoncé une seule fois


def test_rien_a_annoncer_aucun_message(ctl):
    sync(ctl, rrow(R1))
    assert ctl._iface.bar.pushed == [] and ctl._iface.bar.infos == []


def ctl_tr(key, **kw):
    from constructel_bridge.i18n import tr

    return tr(key, **kw)


# -- journal des états --------------------------------------------------------------------------

def test_etat_signale_au_journal_une_seule_fois(ctl, tmp_path):
    from constructel_bridge import bridge_collections_sql as sql
    from constructel_bridge import bridge_collections_store as store

    sync(ctl, rrow(R1))
    broken = f24.FakeConn({sql.FN["resource_fetch"]: f24.PgError("57014", message="statement timeout")})
    ctl._fetch = lambda rid: store.fetch_resource(broken, rid)
    sync(ctl, rrow(R1, 2))                                 # v2 non récupérée : v1 conservée
    sync(ctl, rrow(R1, 2))
    kept = [line for line in ctl.logs if line.startswith("Ressources : Export B1 : ")]
    assert kept == ["Ressources : Export B1 : " + ctl_tr("res.state_kept_download", version="v1")]


# -- doublon chez l'auteur ----------------------------------------------------------------------

def test_ma_source_liee_dans_les_scripts_processing_pas_chargee_deux_fois(ctl, tmp_path):
    scripts = tmp_path / "processing" / "scripts"
    scripts.mkdir(parents=True)
    source = scripts / "export_b1.py"
    source.write_bytes(b"# source")
    pub.LinkStore(tmp_path / "constructel_bridge" / "resources" / "links.json").record(str(source), R1, [])
    ctl._processing_folders = lambda: ((str(scripts),), ())
    sync(ctl, rrow(R1), rrow(R2))
    names = sorted(a.name() for a in ctl._provider.algorithms())
    assert names == [sh.shared_algorithm_name(R2, "controle")]
    assert any("source liée déjà dans Processing" in line and R1 in line for line in ctl.logs)
    assert all(r.resource_id != R1 for r in ctl._rows())
    source.unlink()                                        # source supprimée : la copie partagée revient
    sync(ctl, rrow(R1), rrow(R2))
    assert sorted(a.name() for a in ctl._provider.algorithms()) == sorted(
        [sh.shared_algorithm_name(R1, "export_b1"), sh.shared_algorithm_name(R2, "controle")])


def test_dossiers_processing_illisibles_rien_ecarte(ctl, tmp_path):
    def broken():
        raise RuntimeError("Processing désactivé")

    pub.LinkStore(tmp_path / "constructel_bridge" / "resources" / "links.json").record(str(tmp_path / "x.py"), R1, [])
    ctl._processing_folders = broken
    sync(ctl, rrow(R1))
    assert [a.name() for a in ctl._provider.algorithms()] == [sh.shared_algorithm_name(R1, "export_b1")]
    assert any("Processing désactivé" in line for line in ctl.logs)


def test_dossiers_processing_lus_par_les_fonctions_de_qgis(res, monkeypatch, tmp_path):  # noqa: F811
    import types

    script_utils = types.ModuleType("processing.script.ScriptUtils")
    script_utils.scriptsFolders = lambda: [str(tmp_path / "a"), "", str(tmp_path / "b")]
    modeler_utils = types.ModuleType("processing.modeler.ModelerUtils")
    modeler_utils.ModelerUtils = types.SimpleNamespace(modelsFolders=lambda: [str(tmp_path / "m")])
    for name, module in (("processing", types.ModuleType("processing")),
                         ("processing.script", types.ModuleType("processing.script")),
                         ("processing.script.ScriptUtils", script_utils),
                         ("processing.modeler", types.ModuleType("processing.modeler")),
                         ("processing.modeler.ModelerUtils", modeler_utils)):
        monkeypatch.setitem(sys.modules, name, module)
    assert res._processing_folders() == ((str(tmp_path / "a"), str(tmp_path / "b")), (str(tmp_path / "m"),))
    monkeypatch.setitem(sys.modules, "processing.script.ScriptUtils", None)
    assert res._processing_folders() == ((), (str(tmp_path / "m"),))


# -- i18n ---------------------------------------------------------------------------------------

KEYS_242 = ["res.menu_refresh", "res.menu_review", "res.menu_review_count", "res.menu_log", "res.pending_notice",
            "res.review_button", "res.review_none", "res.review_done", "res.widened_notice", "menu.coll_delete",
            "menu.coll_add_other"]


@pytest.mark.parametrize("key", KEYS_242)
def test_cles_242_dans_les_trois_langues_memes_variables(key):
    from constructel_bridge.i18n.translations import TRANSLATIONS

    placeholder = re.compile(r"\{([a-z_]+)\}")
    for lang in ("en", "fr", "pt"):
        assert TRANSLATIONS[lang][key].strip(), (lang, key)
    expected = set(placeholder.findall(TRANSLATIONS["en"][key]))
    for lang in ("fr", "pt"):
        assert set(placeholder.findall(TRANSLATIONS[lang][key])) == expected, (lang, key)


def test_libelles_fr_242():
    from constructel_bridge.i18n.translations import TRANSLATIONS

    fr = TRANSLATIONS["fr"]
    assert fr["res.menu_refresh"] == "Actualiser les ressources"
    assert fr["res.menu_review"] == "Ressources à approuver…" and fr["res.review_button"] == "Examiner…"
    assert fr["menu.coll_delete"] == "Supprimer de Bridge…"
    assert "J'ai vu" in fr["res.widened_notice"] and fr["coll.res_ack"] == "J'ai vu"
