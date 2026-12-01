"""Bridge 2.3 (panneau Ressources, lot 2) : empreinte de contenu du catalogue
Constructel, lecture de metadata.ini, extraction sûre, index et purge de la
copie locale. Module sans Qt ni qgis (bridge_resources_catalog)."""
from __future__ import annotations

import ast
import configparser
import importlib
import importlib.util
import io
import json
import sys
import warnings
import zipfile
from pathlib import Path

import pytest

from constructel_bridge import bridge_resources_catalog as cat

REPO_ROOT = Path(__file__).resolve().parents[3]
RESOURCE_REPO = REPO_ROOT / "resource-repo"
PLUGIN_DIR = REPO_ROOT / "plugin-repo" / "packages" / "constructel_bridge"
REAL_METADATA_TEXT = (RESOURCE_REPO / "metadata.ini").read_text(encoding="utf-8")


def _load_package_collection():
    spec = importlib.util.spec_from_file_location(
        "package_collection_bridge23", RESOURCE_REPO / "package_collection.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pc = _load_package_collection()


def sections_with_sha():
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(REAL_METADATA_TEXT)
    return [(name, parser[name]["sha256"]) for name in parser.sections() if parser[name].get("sha256")]


def zip_of(name, with_dirs=False):
    files = pc.ALLOWLISTS[name]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        if with_dirs:
            for directory in sorted({f.split("/")[0] + "/" for f in files if "/" in f}):
                archive.writestr(directory, b"")
        for rel in files:
            archive.write(RESOURCE_REPO / "collections" / name / rel, rel)
    return zipfile.ZipFile(io.BytesIO(buffer.getvalue()))


def make_zip(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def sha_of(files: dict) -> str:
    return cat.zip_content_sha256(zipfile.ZipFile(io.BytesIO(make_zip(files))))


# --- Task 1 : empreinte et metadata.ini --------------------------------------


def test_empreinte_bridge_conforme_metadata_ini_reel():
    for name, expected in sections_with_sha():
        assert cat.zip_content_sha256(zip_of(name)) == expected, name
        assert cat.zip_content_sha256(zip_of(name, with_dirs=True)) == expected, name
    assert {n for n, _ in sections_with_sha()} == {
        "asbuilt_depth_geocoder", "layers_to_atlas", "merge_gpkg_by_jms"}


def test_empreinte_egale_package_collection_casse_et_unicode(tmp_path):
    names = ["b.txt", "B.txt", "Z/x.txt", "a/é.txt", "a/é.txt"]
    files = {}
    for i, name in enumerate(names):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = f"contenu {i}".encode()
        path.write_bytes(data)
        files[name] = data
    archive = zipfile.ZipFile(io.BytesIO(make_zip(files)))
    assert cat.zip_content_sha256(archive) == pc.content_sha256(tmp_path, names)
    assert sorted(names)[0] == "B.txt"
    # le fichier NFD renommé en NFC (« a/ébis » pour ne pas écraser l'autre) : autre empreinte
    nfd_to_nfc = {("a/ébis.txt" if k == "a/é.txt" else k): v for k, v in files.items()}
    nfd_kept = {("a/ébis.txt" if k == "a/é.txt" else k): v for k, v in files.items()}
    assert sha_of(nfd_to_nfc) != sha_of(nfd_kept)


def test_empreinte_zip_refuse_doublon():
    buffer = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("processing/a.py", b"1")
            archive.writestr("processing/a.py", b"2")
    with pytest.raises(cat.CatalogueError) as info:
        cat.zip_content_sha256(zipfile.ZipFile(io.BytesIO(buffer.getvalue())))
    assert info.value.code == "duplicate_entry"


def test_empreinte_arborescence_ignore_pycache(tmp_path):
    files = {"processing/a.py": b"x = 1\n", "README.txt": b"lisez-moi", "svg/logo.svg": b"<svg/>"}
    for name, data in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(data)
    (tmp_path / "processing/__pycache__").mkdir()
    (tmp_path / "processing/__pycache__/a.cpython-39.pyc").write_bytes(b"\0\0")
    assert cat.tree_content_sha256(tmp_path) == sha_of(files)


def test_parse_metadata_lit_les_collections_processing():
    entries, rejected = cat.parse_metadata(REAL_METADATA_TEXT)
    assert [e.id for e in entries] == ["merge_gpkg_by_jms", "asbuilt_depth_geocoder", "layers_to_atlas"]
    geo = entries[1]
    assert geo.version == "1.5.0" and geo.projets == ("GOFIBER",) and len(geo.sha256) == 64
    assert geo.name == "Géocodeur As-Built (profondeur de pose)"
    assert entries[0].projets == ()
    assert rejected == []


def test_parse_metadata_ecarte_id_et_empreinte_invalides():
    text = ("[general]\ncollections=../../python,a/b,MAJ,court,ok,absente\n"
            "[../../python]\nname=x\nsha256=" + "0" * 64 + "\n[a/b]\nname=x\nsha256=" + "0" * 64 + "\n"
            "[MAJ]\nname=x\nsha256=" + "A" * 64 + "\n[court]\nname=x\nsha256=abc\n"
            "[ok]\nname=Ok\nsha256=" + "1" * 64 + "\n")
    entries, rejected = cat.parse_metadata(text)
    assert [e.id for e in entries] == ["ok"]
    assert entries[0].version == ""
    assert dict(rejected) == {"../../python": "unsafe_id", "a/b": "unsafe_id", "MAJ": "bad_sha",
                              "court": "bad_sha", "absente": "missing_section"}


def test_parse_metadata_projets_multiples_et_espaces():
    text = ("[general]\ncollections=c\n[c]\nname=C\nversion=2.0\nprojets= GOFIBER , ORFEO,,\n"
            "sha256=" + "2" * 64 + "\n")
    entries, _ = cat.parse_metadata(text)
    assert entries[0].projets == ("GOFIBER", "ORFEO")


def test_parse_metadata_sans_general_leve():
    with pytest.raises(cat.CatalogueError):
        cat.parse_metadata("[c]\nname=C\n")


def _env_default(module_file: str, constant: str):
    """(variable d'environnement, défaut) de ``CONST = os.environ.get(VAR, DEFAUT)``."""
    tree = ast.parse((PLUGIN_DIR / module_file).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == constant for t in node.targets):
            call = node.value
            return tuple(ast.literal_eval(arg) for arg in call.args)
    raise AssertionError(constant)


def test_url_catalogue_identique_a_resource_sharing(monkeypatch):
    # bridge_onboarding hérite de QWizard à l'import : comparaison sur le source
    assert _env_default("bridge_onboarding.py", "RESOURCE_SHARING_REPO_URL") == (
        "CONSTRUCTEL_RESOURCE_REPO_URL", "http://192.168.160.31:9080/")
    assert _env_default("bridge_resources_catalog.py", "CATALOGUE_URL") == _env_default(
        "bridge_onboarding.py", "RESOURCE_SHARING_REPO_URL")
    # copie isolée du module (jamais reload de cat : les autres tests gardent ses objets)
    def fresh_url():
        spec = importlib.util.spec_from_file_location(
            "bridge_resources_catalog_url_probe", PLUGIN_DIR / "bridge_resources_catalog.py")
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)  # dataclasses relit sys.modules
        spec.loader.exec_module(module)
        return module.CATALOGUE_URL

    monkeypatch.delenv("CONSTRUCTEL_RESOURCE_REPO_URL", raising=False)
    assert fresh_url() == "http://192.168.160.31:9080/"
    monkeypatch.setenv("CONSTRUCTEL_RESOURCE_REPO_URL", "http://exemple.invalid/repo")
    assert fresh_url() == "http://exemple.invalid/repo/"


# --- Task 2 : extraction sûre, index, purge ----------------------------------

FILES = {"processing/a.py": b"x = 1\n", "svg/logo.svg": b"<svg/>", "README.txt": b"lisez-moi"}


def entry_for(files, entry_id="atlas", sha=None, version="1.0.0", projets=()):
    return cat.CatalogueEntry(id=entry_id, name="Atlas", version=version,
                              sha256=sha or sha_of(files), projets=projets, description="d")


def zip_with_raw_names(files: dict) -> bytes:
    """Zip dont les noms sont posés tels quels (ZipInfo), même dangereux."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(zipfile.ZipInfo(name), data)
    return buffer.getvalue()


@pytest.mark.parametrize("name", ["../x.py", "/etc/x", "a/../../x", "C:/x", "a\\b.py", "a//b", "./a",
                                  "p/__pycache__/x.pyc", "", "a/./b", "a\0b", "a/"])
def test_safe_member_path_refuse(name):
    assert cat.safe_member_path(name) is None


def test_safe_member_path_accepte():
    assert cat.safe_member_path("processing/a.py").as_posix() == "processing/a.py"
    assert cat.safe_member_path("README.txt").as_posix() == "README.txt"


def test_dossier_nomme_par_16_premiers_caracteres(tmp_path):
    entry = entry_for(FILES)
    path = cat.extract_verified(make_zip(FILES), entry, tmp_path)
    assert path == tmp_path / entry.id / entry.sha256[:16]
    assert cat.copy_dir(tmp_path, entry.id, entry.sha256) == path
    assert cat.verified_copy(tmp_path, entry.id, entry.sha256) == path


def test_extraction_verifiee_pose_l_arborescence(tmp_path):
    entry = entry_for(FILES)
    path = cat.extract_verified(make_zip(FILES), entry, tmp_path)
    assert (path / "processing/a.py").read_bytes() == b"x = 1\n" and (path / "svg/logo.svg").exists()
    assert list((tmp_path / ".staging").iterdir()) == []
    assert cat.tree_content_sha256(path) == entry.sha256


def test_extraction_refuse_chemins_dangereux(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    for evil in ("../../evil.py", "/abs/evil.py", "C:/evil.py", "a\\evil.py", "processing/__pycache__/x.pyc"):
        files = {"processing/a.py": b"x = 1\n", evil: b"boum"}
        data = zip_with_raw_names(files)
        entry = entry_for(files, sha=cat.zip_content_sha256(zipfile.ZipFile(io.BytesIO(data))))
        with pytest.raises(cat.CatalogueError) as info:
            cat.extract_verified(data, entry, root)
        assert info.value.code == "unsafe_path", evil
        assert not (tmp_path / "evil.py").exists() and not (root / entry.id).exists()
        assert not (root / ".staging").exists() or list((root / ".staging").iterdir()) == []


def test_extraction_refuse_empreinte_non_conforme(tmp_path):
    entry = entry_for(FILES, sha="0" * 64)
    with pytest.raises(cat.CatalogueError) as info:
        cat.extract_verified(make_zip(FILES), entry, tmp_path)
    assert info.value.code == "hash_mismatch"
    assert not (tmp_path / entry.id).exists()


def test_extraction_refuse_doublon(tmp_path):
    buffer = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("processing/a.py", b"1")
            archive.writestr("processing/a.py", b"2")
    with pytest.raises(cat.CatalogueError) as info:
        cat.extract_verified(buffer.getvalue(), entry_for(FILES, sha="1" * 64), tmp_path)
    assert info.value.code == "duplicate_entry"


def test_extraction_refuse_zip_trop_gros(tmp_path, monkeypatch):
    entry = entry_for(FILES)
    with monkeypatch.context() as m:
        m.setattr(cat, "MAX_UNCOMPRESSED_BYTES", 10)
        with pytest.raises(cat.CatalogueError) as info:
            cat.extract_verified(make_zip(FILES), entry, tmp_path)
        assert info.value.code == "too_large"
    with monkeypatch.context() as m:
        m.setattr(cat, "MAX_ENTRIES", 1)
        with pytest.raises(cat.CatalogueError) as info:
            cat.extract_verified(make_zip(FILES), entry, tmp_path)
        assert info.value.code == "too_large"
    with monkeypatch.context() as m:
        m.setattr(cat, "MAX_ZIP_BYTES", 10)
        with pytest.raises(cat.CatalogueError) as info:
            cat.extract_verified(make_zip(FILES), entry, tmp_path)
        assert info.value.code == "too_large"
    with pytest.raises(cat.CatalogueError) as info:
        cat.extract_verified(b"pas un zip", entry, tmp_path)
    assert info.value.code == "bad_zip"
    assert not (tmp_path / entry.id).exists()


def test_extraction_remplace_une_cible_alteree(tmp_path):
    entry = entry_for(FILES)
    path = cat.extract_verified(make_zip(FILES), entry, tmp_path)
    (path / "processing/a.py").write_bytes(b"x = 2\n")
    assert cat.verified_copy(tmp_path, entry.id, entry.sha256) is None
    again = cat.extract_verified(make_zip(FILES), entry, tmp_path)
    assert again == path and (path / "processing/a.py").read_bytes() == b"x = 1\n"


def test_verified_copy_refuse_id_ou_empreinte_invalides(tmp_path):
    assert cat.verified_copy(tmp_path, "../x", "0" * 64) is None
    assert cat.verified_copy(tmp_path, "atlas", "abc") is None
    assert cat.verified_copy(tmp_path, "atlas", "0" * 64) is None


def make_index(*items):
    return cat.CatalogueIndex(read_at="2026-12-01T14:32:00+01:00", source_url="http://x/", entries=tuple(items))


def test_index_aller_retour(tmp_path):
    e1 = entry_for(FILES, projets=("GOFIBER",))
    e2 = entry_for(FILES, entry_id="b", sha="2" * 64)
    index = make_index(cat.IndexEntry(e1, cat.STATE_OK, "", e1.sha256, "1.0.0"),
                       cat.IndexEntry(e2, cat.STATE_UNAVAILABLE, "hash", None, ""))
    cat.write_index(tmp_path, index)
    assert cat.read_index(tmp_path) == index and not (tmp_path / "index.json.tmp").exists()
    data = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert data["format"] == 1 and data["collections"][0]["projets"] == ["GOFIBER"]


def test_index_absent_rend_none(tmp_path):
    assert cat.read_index(tmp_path / "nulle-part") is None


@pytest.mark.parametrize("content", [
    "", "{", "[]", '{"format": 2, "collections": []}',
    '{"format": 1, "read_at": "x", "source_url": "u", "collections": [{"id": "../x"}]}',
    '{"format": 1, "read_at": "x", "source_url": "u", "collections": "x"}',
    '{"format": 1, "read_at": "x", "source_url": "u", "collections": [{"id": "a", "name": "A", "version": "1",'
    ' "sha256": "' + "1" * 64 + '", "projets": [], "description": "", "state": "ok", "reason": "",'
    ' "local_sha": "../../x", "local_version": "1"}]}',
    '{"format": 1, "read_at": "x", "source_url": "u", "collections": [{"id": "a", "name": "A", "version": "1",'
    ' "sha256": "' + "1" * 64 + '", "projets": [], "description": "", "state": "bizarre", "reason": "",'
    ' "local_sha": null, "local_version": ""}]}',
])
def test_index_corrompu_rend_none(tmp_path, content):
    (tmp_path / "index.json").write_text(content, encoding="utf-8")
    assert cat.read_index(tmp_path) is None


def test_index_octets_invalides_rend_none(tmp_path):
    (tmp_path / "index.json").write_bytes(b"\xff\xfe\x00")
    assert cat.read_index(tmp_path) is None


def test_purge_garde_les_versions_indexees(tmp_path):
    sha1, sha2, sha3 = "1" * 64, "2" * 64, "3" * 64
    for rel in (f"a/{sha1[:16]}", f"a/{sha2[:16]}", f"b/{sha3[:16]}", ".staging/x"):
        (tmp_path / rel).mkdir(parents=True)
        (tmp_path / rel / "f.txt").write_text("x")
    (tmp_path / "index.json").write_text("{}")
    outside = tmp_path.parent / f"{tmp_path.name}-dehors"
    outside.mkdir()
    cat.purge(tmp_path, {"a": sha2})
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.glob("*/*")) == [f"a/{sha2[:16]}"]
    assert (tmp_path / "index.json").exists() and outside.exists()


def test_catalogue_root():
    assert cat.catalogue_root("/profil") == Path("/profil/constructel_bridge/resources/catalogue")


# --- Revue finale I3 : plage de versions QGIS de la collection ----------------


def test_parse_metadata_lit_la_plage_de_versions_qgis():
    entries, _ = cat.parse_metadata(REAL_METADATA_TEXT)
    atlas = next(e for e in entries if e.id == "layers_to_atlas")
    assert (atlas.qgis_min, atlas.qgis_max) == ("3.44", "4.99")


@pytest.mark.parametrize("qmin, qmax, version, ok", [
    ("3.44", "4.99", 32800, False), ("3.44", "4.99", 34400, True), ("3.44", "4.99", 34412, True),
    ("3.44", "4.99", 49900, True), ("3.28", "3.99", 40000, False), ("", "", 32800, True),
    ("pas une version", "", 32800, True), ("3.28", "4.99", None, True),
])
def test_version_qgis_supportee(qmin, qmax, version, ok):
    entry = cat.CatalogueEntry("a", "A", "1", "1" * 64, (), "", qmin, qmax)
    assert cat.qgis_version_supported(entry, version) is ok


def test_index_aller_retour_avec_plage_et_ancien_index_sans_plage(tmp_path):
    e = cat.CatalogueEntry("a", "A", "1", "1" * 64, (), "", "3.44", "4.99")
    index = make_index(cat.IndexEntry(e, cat.STATE_OK, "", e.sha256, "1"))
    cat.write_index(tmp_path, index)
    assert cat.read_index(tmp_path) == index
    data = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    for item in data["collections"]:
        del item["qgis_min"], item["qgis_max"]
    (tmp_path / "index.json").write_text(json.dumps(data), encoding="utf-8")
    assert cat.read_index(tmp_path).entries[0].entry.qgis_min == ""


def test_plan_loading_ecarte_une_collection_hors_de_sa_plage_qgis(tmp_path):
    files = {"processing/a.py": b"x = 1\n"}
    data = make_zip(files)
    entry = cat.CatalogueEntry("atlas", "Atlas", "1.2.0", sha_of(files), (), "", "3.44", "4.99")
    cat.extract_verified(data, entry, tmp_path)
    index = make_index(cat.IndexEntry(entry, cat.STATE_OK, "", entry.sha256, "1.2.0"))
    assert cat.plan_loading(index, tmp_path, None, 32800) == ([], {})
    assert [c.entry.id for c in cat.plan_loading(index, tmp_path, None, 34400)[0]] == ["atlas"]
    assert [c.entry.id for c in cat.plan_loading(index, tmp_path, None)[0]] == ["atlas"]
