"""Bridge 2.4.2 : fiabilité des ressources (audit du 07/12).

Chaque correctif a son test, qui échoue sur la 2.4.1 :

- staging plus long que la copie finale (limite Windows de 260 caractères :
  un joint qui tient dans la copie échouait à l'écriture, « copie pas à jour ») ;
- scripts ``@alg`` jamais chargés (publiés sans erreur, absents de Processing) ;
- script sans algorithme chargé « sans erreur » : absent sans trace au journal ;
- doublon chez l'auteur : la copie Constructel de sa ressource s'ajoutait à sa
  source liée, déjà chargée par Processing (``script:``) ;
- ressources partagées rangées par collection dans Processing (``group()``).

Non-régression documentée : l'empreinte d'une ressource partagée est
l'empreinte de CONTENU (chemin, taille, octets), jamais le sha256 du fichier.
"""
from __future__ import annotations

import hashlib
import importlib
import io
import os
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

SCRIPT_ALG = b'''
from qgis.processing import alg

@alg(name="trace_amont", label="Trace amont", group="reseau", group_label="Reseau")
def trace_amont(instance, parameters, context, feedback, inputs):
    return {}
'''

SCRIPT_CLASS = b'''
from qgis.core import QgsProcessingAlgorithm
class Trace(QgsProcessingAlgorithm):
    def name(self): return "trace_amont_mro"
    def displayName(self): return "Trace amont vers le MRO"
    def group(self): return "Mon groupe"
    def groupId(self): return "mon_groupe"
    def createInstance(self): return Trace()
'''

SCRIPT_NONE = b"x = 1\n"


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


def shared_plan(root, content: bytes, rid=RID, collections=(("c1", "Outils GoFiber"),), mine=False,
                kind="script"):
    """Plan chargeable d'une ressource de confiance rangée dans *collections*."""
    name = sh.main_name(kind)
    files = ((name, content),)
    sha = pub.resource_digest(dict(files))
    row = f24.resource_row(id=rid, kind=kind, sha256=sha, is_owner=mine, owner="jlemaire",
                           updated_by_user_id="u-moi" if mine else "u-autre", session_user_id="u-moi",
                           collection_ids=[c for c, _ in collections])
    snapshot = f24.snapshot(collections=[f24.collection_row(id=c, name=n) for c, n in collections],
                            items=[f24.item_row(collection_id=c, resource_id=rid, is_mine=mine)
                                   for c, _ in collections],
                            resources=[row])
    result = sh.sync_shared(root, snapshot, lambda _rid: store.FetchResult(1, sha, files), None, "t", "moi")
    loadable, _pending, _altered = sh.plan_shared(result.index, root, lambda _rid: sha)
    return loadable, result.index


def catalogue_plan(root, files: dict):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    data = buffer.getvalue()
    digest = cat.zip_content_sha256(zipfile.ZipFile(io.BytesIO(data)))
    entry = cat.CatalogueEntry(id="reseau", name="Réseau", version="1.0.0", sha256=digest, projets=(),
                               description="")
    cat.extract_verified(data, entry, root)
    index = cat.CatalogueIndex("t", "http://x/", (cat.IndexEntry(entry, cat.STATE_OK, "", digest, "1.0.0"),))
    return cat.plan_loading(index, root, None)[0]


# -- staging ----------------------------------------------------------------------------------

def _replaces(monkeypatch, module):
    calls = []
    real = os.replace

    def spy(src, dst):
        calls.append((str(src), str(dst)))
        return real(src, dst)

    monkeypatch.setattr(module.os, "replace", spy)
    return calls


def test_staging_partage_plus_court_que_la_copie(tmp_path, monkeypatch):
    calls = _replaces(monkeypatch, sh)
    files = (("script.py", b"x = 1\n"), ("styles/b1.qml", b"<qgis/>"))
    sh.write_copy(tmp_path, RID, store.FetchResult(1, pub.resource_digest(dict(files)), files))
    (src, dst), = [c for c in calls if not c[0].endswith(".tmp")]
    assert os.path.basename(os.path.dirname(src)) == cat.STAGING
    assert len(src) <= len(dst), (src, dst)


def test_staging_catalogue_plus_court_que_la_copie(tmp_path, monkeypatch):
    calls = _replaces(monkeypatch, cat)
    catalogue_plan(tmp_path, {"processing/a.py": SCRIPT_CLASS, "styles/b1.qml": "<qgis/>"})
    (src, dst), = calls
    assert os.path.basename(os.path.dirname(src)) == cat.STAGING
    assert len(src) <= len(dst), (src, dst)


def test_staging_jamais_plus_long_que_la_copie_meme_identifiant_court(tmp_path):
    # « .staging/ » + 8 = 17 caractères, « <id>/ » + 16 >= 17 : vrai quel que soit l'identifiant
    for entry_id in ("a", "reseau", RID):
        staging = cat.staging_dir(tmp_path)
        final = cat.copy_dir(tmp_path, entry_id, "f" * 64)
        assert len(str(staging)) <= len(str(final)), (entry_id, staging, final)
        assert staging.parent == tmp_path / cat.STAGING and not staging.exists()


def test_staging_evite_un_dossier_existant(tmp_path, monkeypatch):
    names = iter(["a" * 32, "a" * 32, "b" * 32])
    monkeypatch.setattr(cat.uuid, "uuid4", lambda: type("U", (), {"hex": next(names)})())
    (tmp_path / cat.STAGING / ("a" * cat.STAGING_NAME_CHARS)).mkdir(parents=True)
    assert cat.staging_dir(tmp_path).name == "b" * cat.STAGING_NAME_CHARS


# -- empreinte (non-régression : profil de Simon, 07/12) ---------------------------------------

def test_empreinte_de_contenu_et_non_sha256_du_fichier(tmp_path):
    data = b"# trace_amont_mro\n" * 1016          # 18 288 octets, comme le script de la collection « tst »
    content_sha = pub.resource_digest({"script.py": data})
    assert content_sha != hashlib.sha256(data).hexdigest()   # 19a9ca1d… vs 4428c22e… : attendu
    assert content_sha == hashlib.sha256(b"script.py\0" + str(len(data)).encode() + b"\0" + data).hexdigest()
    path = sh.write_copy(tmp_path, RID, store.FetchResult(1, content_sha, (("script.py", data),)))
    assert cat.tree_content_sha256(path) == content_sha and cat.verified_copy(tmp_path, RID, content_sha) == path


# -- scripts @alg et scripts vides -------------------------------------------------------------

def test_script_alg_du_catalogue_charge(tmp_path, provider):
    provider.set_plan(catalogue_plan(tmp_path, {"processing/trace.py": SCRIPT_ALG}))
    provider.refreshAlgorithms()
    report = provider.load_report()["reseau"]
    assert report.algorithm_ids == ("constructel:trace_amont",) and report.errors == ()
    assert provider.algorithm("trace_amont").createInstance().name() == "trace_amont"


def test_script_alg_partage_charge_sous_son_identifiant_stable(tmp_path, provider):
    plan, _ = shared_plan(tmp_path, SCRIPT_ALG)
    provider.set_shared_plan(plan)
    provider.refreshAlgorithms()
    name = f"r{UUID(RID).hex}_trace_amont"
    alg = provider.algorithm(name)
    assert alg is not None and alg.displayName() == "Trace amont"
    assert alg.createInstance().name() == name and alg.createInstance().group() == "Outils GoFiber"
    assert provider.load_report()[f"shared:{RID}"].errors == ()


def test_fabrique_alg_videe_apres_chargement(tmp_path, provider):
    from qgis.processing import alg

    plan, _ = shared_plan(tmp_path, SCRIPT_ALG)
    provider.set_shared_plan(plan)
    provider.refreshAlgorithms()
    provider.refreshAlgorithms()
    assert alg.instances == [] and len(provider.algorithms()) == 1


def test_script_sans_algorithme_erreur_au_journal(tmp_path, provider):
    plan, _ = shared_plan(tmp_path, SCRIPT_NONE)
    provider.set_shared_plan(plan)
    provider.set_plan(catalogue_plan(tmp_path / "catalogue", {"processing/vide.py": SCRIPT_NONE}))
    provider.refreshAlgorithms()
    report = provider.load_report()
    assert report[f"shared:{RID}"].errors and report["reseau"].errors
    assert provider.algorithms() == []


def test_module_d_aide_et_modele_seuls_pas_d_erreur(tmp_path, provider):
    # un module d'aide sans algorithme à côté d'un modèle : la collection a un
    # algorithme (le modèle), aucune erreur « aucun algorithme »
    provider.set_plan(catalogue_plan(tmp_path, {"processing/outils.py": SCRIPT_NONE,
                                                "models/controle.model3": '{"name": "controle"}'}))
    provider.refreshAlgorithms()
    report = provider.load_report()["reseau"]
    assert report.algorithm_ids == ("constructel:controle",) and report.errors == ()


def test_module_d_aide_a_cote_d_un_script_pas_d_erreur(tmp_path, provider):
    provider.set_plan(catalogue_plan(tmp_path, {"processing/outils.py": SCRIPT_NONE,
                                                "processing/trace.py": SCRIPT_CLASS}))
    provider.refreshAlgorithms()
    report = provider.load_report()["reseau"]
    assert report.algorithm_ids == ("constructel:trace_amont_mro",) and report.errors == ()


def test_classe_qui_ne_s_instancie_pas_signalee_sans_ecarter_les_autres(tmp_path, provider):
    abstract = SCRIPT_CLASS + b"""
class Base(QgsProcessingAlgorithm):
    def __init__(self, obligatoire):
        super().__init__()
"""
    plan, _ = shared_plan(tmp_path, abstract)
    provider.set_shared_plan(plan)
    provider.refreshAlgorithms()
    report = provider.load_report()[f"shared:{RID}"]
    assert report.algorithm_ids == (f"constructel:r{UUID(RID).hex}_trace_amont_mro",)
    assert len(report.errors) == 1 and report.errors[0].startswith("script.py : Base : TypeError")


# -- rangement par collection ------------------------------------------------------------------

def test_ressource_partagee_rangee_dans_sa_collection(tmp_path, provider):
    plan, _ = shared_plan(tmp_path, SCRIPT_CLASS, collections=(("c2", "Zèbre"), ("c1", "Outils GoFiber")))
    mine, _ = shared_plan(tmp_path, SCRIPT_CLASS, rid=RID2, collections=(), mine=True)
    provider.set_shared_plan(plan + mine)
    provider.refreshAlgorithms()
    shared = provider.algorithm(f"r{UUID(RID).hex}_trace_amont_mro")
    assert (shared.group(), shared.groupId()) == ("Outils GoFiber", "bridge_c1")
    assert shared.createInstance().group() == "Outils GoFiber"
    orphan = provider.algorithm(f"r{UUID(RID2).hex}_trace_amont_mro")
    from constructel_bridge.i18n import tr

    assert orphan.groupId() == "bridge_mine" and orphan.group() == tr("res.group_mine")


# -- doublon chez l'auteur ---------------------------------------------------------------------

def test_source_liee_dans_les_scripts_processing_non_chargee(tmp_path):
    scripts = tmp_path / "processing" / "scripts"
    scripts.mkdir(parents=True)
    source = scripts / "trace_amont_mro.py"
    source.write_bytes(SCRIPT_CLASS)
    plan, index = shared_plan(tmp_path / "shared", SCRIPT_CLASS, mine=True)
    links = {RID: str(source)}
    skip = sh.linked_in_processing(index, links.get, (str(scripts),), ())
    assert skip == frozenset({RID})
    loadable, pending, _ = sh.plan_shared(index, tmp_path / "shared", lambda _rid: None, skip=skip)
    assert loadable == [] and pending == frozenset()


def test_source_liee_hors_des_dossiers_processing_chargee(tmp_path):
    elsewhere = tmp_path / "ailleurs"
    elsewhere.mkdir()
    source = elsewhere / "trace_amont_mro.py"
    source.write_bytes(SCRIPT_CLASS)
    scripts = tmp_path / "processing" / "scripts"
    scripts.mkdir(parents=True)
    _plan, index = shared_plan(tmp_path / "shared", SCRIPT_CLASS, mine=True)
    assert sh.linked_in_processing(index, {RID: str(source)}.get, (str(scripts),), ()) == frozenset()
    source.unlink()
    assert sh.linked_in_processing(index, {RID: str(scripts / "absent.py")}.get, (str(scripts),), ()) == frozenset()


def test_ressource_d_autrui_jamais_ecartee(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    source = scripts / "x.py"
    source.write_bytes(SCRIPT_CLASS)
    _plan, index = shared_plan(tmp_path / "shared", SCRIPT_CLASS, mine=False)
    assert sh.linked_in_processing(index, {RID: str(source)}.get, (str(scripts),), ()) == frozenset()


def test_modele_lie_dans_le_dossier_des_modeles(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    source = models / "m.model3"
    source.write_bytes(b"<model/>")
    _plan, index = shared_plan(tmp_path / "shared", b"<model/>", mine=True, kind="model")
    assert sh.linked_in_processing(index, {RID: str(source)}.get, (), (str(models),)) == frozenset({RID})
    assert sh.linked_in_processing(index, {RID: str(source)}.get, (str(models),), ()) == frozenset()


def test_identifiant_de_ressource_d_un_algorithme_partage():
    assert sh.shared_resource_id(sh.shared_algorithm_name(RID, "Export B1")) == RID
    for name in ("export_b1", "r123_x", "layers_to_atlas", "", "r" + "g" * 32 + "_x"):
        assert sh.shared_resource_id(name) is None
