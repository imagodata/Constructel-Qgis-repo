"""Bridge 2.3 (panneau Ressources, lot 2) : fournisseur Processing
« Constructel ». Un script n'est importé qu'après vérification de l'empreinte
de sa copie locale ; une collection qui plante n'arrête pas les autres."""
from __future__ import annotations

import importlib
import io
import json
import sys
import zipfile

import pytest

from constructel_bridge import bridge_resources_catalog as cat
from constructel_bridge_tests.conftest import STUBS_DIR

SCRIPT = '''
import pathlib
pathlib.Path(__file__).with_name("IMPORTED").write_text("1")
from qgis.core import QgsProcessingAlgorithm
if True:
    class A(QgsProcessingAlgorithm):
        def name(self): return "layers_to_atlas"
        def displayName(self): return "Layers to Atlas"
        def createInstance(self): return A()
'''

SCRIPT_X = '''
from qgis.core import QgsProcessingAlgorithm
class X(QgsProcessingAlgorithm):
    def name(self): return "x"
    def displayName(self): return "X"
'''

MODEL = json.dumps({"name": "controle_profondeurs", "children": ["native:buffer"]})


@pytest.fixture
def prov(monkeypatch):
    if str(STUBS_DIR) not in sys.path:
        sys.path.insert(0, str(STUBS_DIR))
    for name in list(sys.modules):
        if name.startswith("qgis") or name == "constructel_bridge.bridge_resources_provider":
            monkeypatch.delitem(sys.modules, name)
    module = importlib.import_module("constructel_bridge.bridge_resources_provider")
    yield module
    for name in list(sys.modules):
        if name.startswith("constructel_bridge_catalogue_"):
            del sys.modules[name]


def make_zip(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def install(root, entry_id, files, projets=()):
    data = make_zip(files)
    digest = cat.zip_content_sha256(zipfile.ZipFile(io.BytesIO(data)))
    entry = cat.CatalogueEntry(id=entry_id, name=entry_id.title(), version="1.0.0", sha256=digest,
                               projets=projets, description="")
    path = cat.extract_verified(data, entry, root)
    return cat.IndexEntry(entry, cat.STATE_OK, "", digest, "1.0.0"), path


def index_of(*items):
    return cat.CatalogueIndex(read_at="2026-12-01T14:32:00+01:00", source_url="http://x/", entries=tuple(items))


def loaded(prov, plan):
    provider = prov.ConstructelProvider()
    provider.set_plan(plan)
    provider.refreshAlgorithms()
    return provider


def test_fournisseur_charge_script_et_modele_sous_constructel(prov, tmp_path):
    item, _ = install(tmp_path, "atlas", {"processing/a.py": SCRIPT, "models/m.model3": MODEL,
                                          "svg/logo.svg": "<svg/>"})
    plan, altered = cat.plan_loading(index_of(item), tmp_path, None)
    assert altered == {}
    provider = loaded(prov, plan)
    assert sorted(a.name() for a in provider.algorithms()) == ["controle_profondeurs", "layers_to_atlas"]
    assert provider.id() == "constructel" and provider.name() == "Constructel"
    assert provider.longName() == "Constructel Bridge"
    report = provider.load_report()["atlas"]
    assert report.algorithm_ids == ("constructel:controle_profondeurs", "constructel:layers_to_atlas") or \
        report.algorithm_ids == ("constructel:layers_to_atlas", "constructel:controle_profondeurs")
    assert set(report.display_names) == {"Layers to Atlas", "controle_profondeurs"}
    assert report.errors == ()


def test_script_seul_identifiant_constructel(prov, tmp_path):
    item, _ = install(tmp_path, "atlas", {"processing/a.py": SCRIPT})
    plan, _ = cat.plan_loading(index_of(item), tmp_path, None)
    assert loaded(prov, plan).load_report()["atlas"].algorithm_ids == ("constructel:layers_to_atlas",)


def test_copie_alteree_jamais_importee(prov, tmp_path):
    item, copy = install(tmp_path, "atlas", {"processing/a.py": SCRIPT})
    (copy / "processing/a.py").write_text(SCRIPT + "\n# modifie")
    plan, altered = cat.plan_loading(index_of(item), tmp_path, None)
    assert plan == [] and altered == {"atlas": "altered"}
    loaded(prov, plan)
    assert not (copy / "processing/IMPORTED").exists()


def test_copie_alteree_entre_plan_et_chargement_jamais_importee(prov, tmp_path):
    item, copy = install(tmp_path, "atlas", {"processing/a.py": SCRIPT})
    plan, _ = cat.plan_loading(index_of(item), tmp_path, None)
    (copy / "processing/a.py").write_text(SCRIPT + "\n# modifie apres le plan")
    provider = loaded(prov, plan)
    assert provider.algorithms() == [] and not (copy / "processing/IMPORTED").exists()
    assert provider.load_report()["atlas"].errors


def test_plan_loading_filtre_projets(tmp_path):
    item_go, _ = install(tmp_path, "geo", {"processing/g.py": SCRIPT_X}, projets=("GOFIBER",))
    item_all, _ = install(tmp_path, "tous", {"processing/t.py": SCRIPT_X})
    index = index_of(item_go, item_all)
    ids = lambda codes: [c.entry.id for c in cat.plan_loading(index, tmp_path, codes)[0]]
    assert ids(frozenset()) == ["tous"]
    assert ids(None) == ["geo", "tous"]
    assert ids(frozenset({"GOFIBER"})) == ["geo", "tous"]
    assert ids(frozenset({"ORFEO"})) == ["tous"]


def test_plan_loading_ignore_les_collections_sans_copie(tmp_path):
    item, _ = install(tmp_path, "atlas", {"processing/a.py": SCRIPT_X})
    gone = cat.IndexEntry(cat.CatalogueEntry("b", "B", "1", "1" * 64, (), ""), cat.STATE_UNAVAILABLE,
                          "hash", None, "")
    plan, altered = cat.plan_loading(index_of(gone, item), tmp_path, None)
    assert [c.entry.id for c in plan] == ["atlas"] and altered == {}
    assert cat.plan_loading(None, tmp_path, None) == ([], {})


def test_script_qui_plante_isole(prov, tmp_path):
    item1, _ = install(tmp_path, "c1", {"processing/a.py": "raise RuntimeError('boum')\n"})
    item2, _ = install(tmp_path, "c2", {"processing/a.py": SCRIPT})
    plan, _ = cat.plan_loading(index_of(item1, item2), tmp_path, None)
    report = loaded(prov, plan).load_report()
    assert "boum" in report["c1"].errors[0] and report["c1"].algorithm_ids == ()
    assert report["c2"].algorithm_ids == ("constructel:layers_to_atlas",)
    from qgis.core import QgsMessageLog
    assert any("boum" in m and tag == "Constructel Bridge" for m, tag, _ in QgsMessageLog._messages)


def test_script_qui_appelle_sys_exit_isole(prov, tmp_path):
    item, _ = install(tmp_path, "c1", {"processing/a.py": "import sys\nsys.exit(3)\n"})
    plan, _ = cat.plan_loading(index_of(item), tmp_path, None)
    report = loaded(prov, plan).load_report()
    assert report["c1"].errors and report["c1"].algorithm_ids == ()


def test_nom_d_algorithme_en_double_garde_le_premier(prov, tmp_path):
    item1, _ = install(tmp_path, "c1", {"processing/x.py": SCRIPT_X})
    item2, _ = install(tmp_path, "c2", {"processing/y.py": SCRIPT_X + "\n# autre"})
    plan, _ = cat.plan_loading(index_of(item1, item2), tmp_path, None)
    provider = loaded(prov, plan)
    report = provider.load_report()
    assert [a.name() for a in provider.algorithms()] == ["x"]
    assert report["c1"].algorithm_ids == ("constructel:x",)
    assert report["c2"].algorithm_ids == () and report["c2"].errors


def test_modele_illisible_isole(prov, tmp_path):
    item, _ = install(tmp_path, "c1", {"models/m.model3": "pas du json", "processing/x.py": SCRIPT_X})
    plan, _ = cat.plan_loading(index_of(item), tmp_path, None)
    report = loaded(prov, plan).load_report()
    assert report["c1"].algorithm_ids == ("constructel:x",) and report["c1"].errors


def test_pas_de_pycache_dans_la_copie(prov, tmp_path):
    item, copy = install(tmp_path, "atlas", {"processing/a.py": SCRIPT_X})
    plan, _ = cat.plan_loading(index_of(item), tmp_path, None)
    loaded(prov, plan)
    assert not list(copy.rglob("__pycache__"))
    assert sys.dont_write_bytecode is False or sys.flags.dont_write_bytecode


def test_classes_importees_ne_sont_pas_des_algorithmes(prov, tmp_path):
    script = ("from qgis.core import QgsProcessingAlgorithm, QgsProcessingModelAlgorithm\n" + SCRIPT_X)
    item, _ = install(tmp_path, "c1", {"processing/x.py": script})
    plan, _ = cat.plan_loading(index_of(item), tmp_path, None)
    assert [a.name() for a in loaded(prov, plan).algorithms()] == ["x"]


def test_collection_sources_enfants_directs(tmp_path):
    for rel in ("processing/b.py", "processing/a.py", "processing/sub/c.py", "models/m.model3",
                "style/s.qml", "processing/notes.txt"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("")
    assert cat.collection_sources(tmp_path) == (
        (tmp_path / "processing/a.py", tmp_path / "processing/b.py"), (tmp_path / "models/m.model3",))
