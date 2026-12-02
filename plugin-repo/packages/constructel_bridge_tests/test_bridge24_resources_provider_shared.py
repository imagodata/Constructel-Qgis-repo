"""Bridge 2.4 (collections, PR C, tâche 14) : le fournisseur « Constructel »
charge les ressources partagées approuvées (modèles, scripts de confiance)
sous un identifiant stable indépendant du propriétaire ; un script à approuver
n'est jamais importé (spec Ressources § 8.5, § 8.6)."""
from __future__ import annotations

import importlib
import io
import json
import sys
import zipfile
from uuid import UUID

import pytest

from constructel_bridge import bridge_collections_store as store
from constructel_bridge import bridge_resources_catalog as cat
from constructel_bridge import bridge_resources_publish as pub
from constructel_bridge import bridge_resources_shared as sh
from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.conftest import STUBS_DIR

RID = "06290000-0000-4000-8000-000000000603"
RID2 = "06290000-0000-4000-8000-000000000604"

SCRIPT_EXPORT_B1 = b'''
from qgis.core import QgsProcessingAlgorithm
class ExportB1(QgsProcessingAlgorithm):
    def name(self): return "export_b1"
    def displayName(self): return "Export B1"
    def createInstance(self): return ExportB1()
'''

SCRIPT_BAD_INIT = b'''
from qgis.core import QgsProcessingAlgorithm
class Needs(QgsProcessingAlgorithm):
    def __init__(self, required):
        super().__init__()
    def name(self): return "needs"
'''

MODEL = json.dumps({"name": "controle_profondeurs", "children": ["native:buffer"]}).encode()


def script_writing(sentinel) -> bytes:
    return (f"import pathlib\npathlib.Path({str(sentinel)!r}).write_text('1')\n").encode() + SCRIPT_EXPORT_B1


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
        if name.startswith(("constructel_bridge_catalogue_", "constructel_bridge_shared_")):
            del sys.modules[name]


@pytest.fixture
def provider(prov):
    from qgis.core import QgsApplication

    registry = QgsApplication.processingRegistry()
    registry.providers.pop(prov.PROVIDER_ID, None)
    instance = prov.ConstructelProvider()
    registry.addProvider(instance)
    yield instance
    registry.removeProvider(instance)


def registry():
    from qgis.core import QgsApplication

    return QgsApplication.processingRegistry()


def make_shared(root, content: bytes, trusted: bool, rid=RID, kind="script", owner="jlemaire"):
    """(plan chargeable, identifiants à approuver) pour une ressource d'autrui."""
    name = sh.main_name(kind)
    files = ((name, content),)
    sha = pub.resource_digest(dict(files))
    row = f24.resource_row(id=rid, kind=kind, sha256=sha, owner=owner, is_owner=False,
                           updated_by_user_id="u-autre", session_user_id="u-moi")
    result = sh.sync_shared(root, f24.snapshot(resources=[row]), lambda _rid: store.FetchResult(1, sha, files),
                            None, "t", "moi")
    loadable, pending, _altered = sh.plan_shared(result.index, root, lambda _rid: sha if trusted else None)
    return loadable, pending


def test_script_a_approuver_jamais_importe(tmp_path, provider):
    sentinel = tmp_path / "importe"
    plan_trusted, pending = make_shared(tmp_path, script_writing(sentinel), trusted=False)
    provider.set_shared_plan(plan_trusted)
    provider.refreshAlgorithms()
    assert not sentinel.exists() and RID in pending and plan_trusted == []
    assert provider.algorithms() == []


def test_script_approuve_identifiant_stable_et_createInstance(tmp_path, provider):
    plan, _ = make_shared(tmp_path, SCRIPT_EXPORT_B1, trusted=True)
    provider.set_shared_plan(plan)
    provider.refreshAlgorithms()
    alg = registry().algorithmById(f"constructel:r{UUID(RID).hex}_export_b1")
    assert alg is not None and alg.createInstance().name() == alg.name() and alg.displayName() == "Export B1"
    report = provider.load_report()[f"shared:{RID}"]
    assert report.algorithm_ids == (f"constructel:r{UUID(RID).hex}_export_b1",)
    assert report.display_names == ("Export B1",) and report.errors == ()


def test_copie_modifiee_apres_le_plan_rien_importe(tmp_path, provider):
    sentinel = tmp_path / "importe"
    plan, _ = make_shared(tmp_path, script_writing(sentinel), trusted=True)
    (plan[0].path / "script.py").write_bytes(script_writing(sentinel) + b"\n# modifie")
    provider.set_shared_plan(plan)
    provider.refreshAlgorithms()
    assert not sentinel.exists() and provider.algorithms() == []
    assert provider.load_report()[f"shared:{RID}"].errors


def test_meme_nom_chez_deux_auteurs_deux_identifiants(tmp_path, provider):
    first, _ = make_shared(tmp_path, SCRIPT_EXPORT_B1, trusted=True, rid=RID, owner="jlemaire")
    second, _ = make_shared(tmp_path, SCRIPT_EXPORT_B1, trusted=True, rid=RID2, owner="mdupont")
    provider.set_shared_plan(first + second)
    provider.refreshAlgorithms()
    names = sorted(a.name() for a in provider.algorithms())
    assert names == sorted([f"r{UUID(RID).hex}_export_b1", f"r{UUID(RID2).hex}_export_b1"])


def test_modele_renomme_stable(tmp_path, provider):
    plan, pending = make_shared(tmp_path, MODEL, trusted=False, kind="model")
    assert pending == frozenset()
    provider.set_shared_plan(plan)
    provider.refreshAlgorithms()
    alg = registry().algorithmById(f"constructel:r{UUID(RID).hex}_controle_profondeurs")
    assert alg is not None and alg.displayName() == "controle_profondeurs"
    assert alg.createInstance().name() == alg.name()
    assert [c.algorithmId() for c in alg.createInstance().childAlgorithms().values()] == ["native:buffer"]


def test_modele_illisible_erreur_de_la_ressource(tmp_path, provider):
    plan, _ = make_shared(tmp_path, b"<pas du json", trusted=True, kind="model")
    provider.set_shared_plan(plan)
    provider.refreshAlgorithms()
    assert provider.algorithms() == [] and provider.load_report()[f"shared:{RID}"].errors


def test_instanciation_en_echec_erreur_journalisee(tmp_path, provider):
    plan, _ = make_shared(tmp_path, SCRIPT_BAD_INIT, trusted=True)
    provider.set_shared_plan(plan)
    provider.refreshAlgorithms()
    assert provider.algorithms() == [] and provider.load_report()[f"shared:{RID}"].errors


def _catalogue_plan(root):
    script = b'''
from qgis.core import QgsProcessingAlgorithm
class A(QgsProcessingAlgorithm):
    def name(self): return "layers_to_atlas"
    def displayName(self): return "Layers to Atlas"
'''
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("processing/a.py", script)
    data = buffer.getvalue()
    digest = cat.zip_content_sha256(zipfile.ZipFile(io.BytesIO(data)))
    entry = cat.CatalogueEntry(id="atlas", name="Atlas", version="1.0.0", sha256=digest, projets=(), description="")
    cat.extract_verified(data, entry, root)
    index = cat.CatalogueIndex("t", "http://x/", (cat.IndexEntry(entry, cat.STATE_OK, "", digest, "1.0.0"),))
    return cat.plan_loading(index, root, None)[0]


def test_catalogue_toujours_charge(tmp_path, provider):
    provider.set_plan(_catalogue_plan(tmp_path / "catalogue"))
    shared, _ = make_shared(tmp_path / "shared", SCRIPT_EXPORT_B1, trusted=True)
    provider.set_shared_plan(shared)
    provider.refreshAlgorithms()
    report = provider.load_report()
    assert report["atlas"].algorithm_ids == ("constructel:layers_to_atlas",)
    assert report[f"shared:{RID}"].algorithm_ids == (f"constructel:r{UUID(RID).hex}_export_b1",)
    provider.set_shared_plan([])
    provider.refreshAlgorithms()
    assert [a.name() for a in provider.algorithms()] == ["layers_to_atlas"]
