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
    monkeypatch.delenv("CONSTRUCTEL_RESOURCE_REPO_URL", raising=False)
    assert importlib.reload(cat).CATALOGUE_URL == "http://192.168.160.31:9080/"
    monkeypatch.setenv("CONSTRUCTEL_RESOURCE_REPO_URL", "http://exemple.invalid/repo")
    assert importlib.reload(cat).CATALOGUE_URL == "http://exemple.invalid/repo/"
    monkeypatch.delenv("CONSTRUCTEL_RESOURCE_REPO_URL")
    importlib.reload(cat)
