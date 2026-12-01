"""Format du catalogue Constructel (lot 1 du panneau Ressources du Bridge).

Empreinte de contenu, version et filtre projets des collections Processing ;
compatibilité Resource Sharing de metadata.ini.
"""

import configparser
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[1]


def _load_module(name="package_catalogue"):
    spec = importlib.util.spec_from_file_location(name, ROOT / "package_collection.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pc = _load_module()


# --- Task 1 : empreinte de contenu et vérification -------------------------


def test_empreinte_independante_ordre(tmp_path):
    (tmp_path / "processing").mkdir()
    (tmp_path / "processing/a.py").write_bytes(b"x = 1\r\n")
    (tmp_path / "README.txt").write_bytes(b"lisez-moi")
    h1 = pc.content_sha256(tmp_path, ["processing/a.py", "README.txt"])
    h2 = pc.content_sha256(tmp_path, ["README.txt", "processing/a.py"])
    assert h1 == h2 and len(h1) == 64
    (tmp_path / "processing/a.py").write_bytes(b"x = 1\n")
    assert pc.content_sha256(tmp_path, ["README.txt", "processing/a.py"]) != h1


def test_empreinte_depend_des_chemins(tmp_path):
    (tmp_path / "a.txt").write_bytes(b"ab")
    (tmp_path / "b.txt").write_bytes(b"")
    (tmp_path / "c.txt").write_bytes(b"a")
    (tmp_path / "d.txt").write_bytes(b"b")
    assert pc.content_sha256(tmp_path, ["a.txt", "b.txt"]) != pc.content_sha256(
        tmp_path, ["c.txt", "d.txt"]
    )


def test_fichiers_collection_ignore_caches(tmp_path):
    (tmp_path / "processing/__pycache__").mkdir(parents=True)
    (tmp_path / "processing/x.py").write_text("")
    (tmp_path / "processing/__pycache__/x.cpython-311.pyc").write_bytes(b"")
    (tmp_path / "svg").mkdir()
    (tmp_path / "svg/.gitkeep").write_text("")
    assert pc.collection_files(tmp_path) == ["processing/x.py"]


def test_is_processing():
    assert pc.is_processing(["processing/a.py", "README.txt"])
    assert pc.is_processing(["models/m.model3"])
    assert not pc.is_processing(["style/cadastral.qml"])


def test_set_metadata_key_remplace_et_ajoute():
    text = "[general]\ncollections=a,b\n\n[a]\nname=A\nversion=1.0.0\n\n[b]\nname=B\n"
    out = pc.set_metadata_key(text, "a", "version", "1.1.0")
    assert "[a]\nname=A\nversion=1.1.0\n" in out and out.count("version=") == 1
    out = pc.set_metadata_key(out, "b", "sha256", "f" * 64)
    assert out.endswith("[b]\nname=B\nsha256=" + "f" * 64 + "\n")
    out2 = pc.set_metadata_key(out, "a", "sha256", "0" * 64)
    assert out2.index("sha256=" + "0" * 64) < out2.index("[b]")


def _copy_layers_to_atlas(tmp_path, monkeypatch, module):
    shutil.copy(ROOT / "metadata.ini", tmp_path / "metadata.ini")
    collection = tmp_path / "collections/layers_to_atlas"
    shutil.copytree(
        ROOT / "collections/layers_to_atlas",
        collection,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "COLLECTION", collection)
    return collection


def test_empreinte_perimee_signale_commande(tmp_path, monkeypatch):
    module = _load_module("package_perime")
    collection = _copy_layers_to_atlas(tmp_path, monkeypatch, module)
    readme = collection / "README.txt"
    readme.write_bytes(readme.read_bytes() + b"\nmodifie")
    with pytest.raises(SystemExit) as exc:
        module.main("layers_to_atlas")
    assert "sha256" in str(exc.value)
    assert "--update-sha layers_to_atlas" in str(exc.value)
    module.main("layers_to_atlas", update_sha=True)
    module.main("layers_to_atlas")
    metadata = configparser.ConfigParser(interpolation=None)
    metadata.read(tmp_path / "metadata.ini", encoding="utf-8")
    assert metadata["layers_to_atlas"]["sha256"] == module.content_sha256(
        collection, module.ALLOWLISTS["layers_to_atlas"]
    )


# --- Task 2 : cliquets sur le dépôt réel -----------------------------------

PROCESSING = ["asbuilt_depth_geocoder", "layers_to_atlas", "merge_gpkg_by_jms"]


def metadata():
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(ROOT / "metadata.ini", encoding="utf-8")
    return parser


def registered():
    return [entry.strip() for entry in metadata()["general"]["collections"].split(",")]


def test_metadata_lisible_par_configparser_par_defaut():
    parser = configparser.ConfigParser()  # interpolation de base, comme Resource Sharing
    parser.read(ROOT / "metadata.ini", encoding="utf-8")
    for name in parser["general"]["collections"].split(","):
        dict(parser[name.strip()])  # lève InterpolationError si un % traîne


def test_collections_processing_couvertes():
    found = sorted(
        name
        for name in registered()
        if pc.is_processing(pc.collection_files(ROOT / "collections" / name))
    )
    assert found == PROCESSING
    assert set(PROCESSING) <= set(pc.ALLOWLISTS)


@pytest.mark.parametrize("name", PROCESSING)
def test_fichier_hors_liste_autorisee_signale(name):
    on_disk = pc.collection_files(ROOT / "collections" / name)
    allowed = sorted(pc.ALLOWLISTS[name])
    extra = sorted(set(on_disk) - set(allowed))
    missing = sorted(set(allowed) - set(on_disk))
    assert on_disk == allowed, f"en trop : {extra} ; manquants : {missing}"


@pytest.mark.parametrize("name", PROCESSING)
def test_version_et_empreinte_a_jour(name):
    section = metadata()[name]
    assert re.fullmatch(r"\d+\.\d+\.\d+", section.get("version", ""))
    assert section.get("sha256") == pc.content_sha256(
        ROOT / "collections" / name, pc.ALLOWLISTS[name]
    ), f"lancer : python3 package_collection.py --update-sha {name}"


def test_projets_format():
    for name in registered():
        value = metadata()[name].get("projets")
        if value is not None:
            assert re.fullmatch(r"[A-Z0-9_]+(,[A-Z0-9_]+)*", value), name
    assert metadata()["asbuilt_depth_geocoder"].get("projets") == "GOFIBER"


# --- Task 3 : zips construits par le serveur -------------------------------

BUILD_SCRIPT = ROOT.parent / "scripts" / "build_resource_zips.sh"


def _build_server_zips(tmp_path, with_cache=False):
    """Rejoue scripts/build_resource_zips.sh (lancé par le hook post-receive)
    sur une copie du catalogue, sans les zips déjà présents."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(BUILD_SCRIPT, tmp_path / "scripts" / BUILD_SCRIPT.name)
    shutil.copytree(
        ROOT,
        tmp_path / "resource-repo",
        ignore=shutil.ignore_patterns("*.zip", "__pycache__", "tests"),
    )
    if with_cache:
        cache = tmp_path / "resource-repo/collections/asbuilt_depth_geocoder/processing/__pycache__"
        cache.mkdir()
        (cache / "x.cpython-311.pyc").write_bytes(b"synthetic")
    subprocess.run(
        ["bash", str(tmp_path / "scripts" / BUILD_SCRIPT.name)],
        check=True,
        capture_output=True,
    )
    return tmp_path / "resource-repo" / "collections"


def test_build_zips_ignore_caches(tmp_path):
    collections = _build_server_zips(tmp_path, with_cache=True)
    with zipfile.ZipFile(collections / "asbuilt_depth_geocoder.zip") as archive:
        names = archive.namelist()
    assert names
    assert not any("__pycache__" in n or n.endswith(".pyc") for n in names)


@pytest.mark.parametrize("name", PROCESSING)
def test_zip_serveur_meme_empreinte(tmp_path, name):
    collections = _build_server_zips(tmp_path)
    with zipfile.ZipFile(collections / f"{name}.zip") as archive:
        files = sorted(n for n in archive.namelist() if not n.endswith("/"))
        archive.extractall(tmp_path / "x")
    assert pc.content_sha256(tmp_path / "x", files) == metadata()[name]["sha256"]


# --- Relecture finale : ce qui part au serveur est ce qui est commité -------

REPO = ROOT.parent


def _git(*args):
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)


needs_git = pytest.mark.skipif(
    _git("rev-parse", "--is-inside-work-tree").returncode != 0,
    reason="hors d'un checkout git",
)


def _allowlisted_paths():
    return [
        f"resource-repo/collections/{name}/{rel}"
        for name in PROCESSING
        for rel in pc.ALLOWLISTS[name]
    ]


@needs_git
def test_fins_de_ligne_figees_par_gitattributes():
    # Un poste Windows (core.autocrlf=true) extrairait en CRLF : l'empreinte
    # calculée en local ne serait pas celle du zip construit par le serveur.
    out = _git("check-attr", "text", "--", *_allowlisted_paths()).stdout
    lines = out.splitlines()
    assert len(lines) == len(_allowlisted_paths())
    assert all(line.endswith(": text: unset") for line in lines), out


@needs_git
def test_fichiers_autorises_suivis_par_git():
    # Le hook du serveur fait checkout -f + clean -fd : un fichier non suivi
    # n'existe pas côté serveur, l'empreinte y serait fausse.
    result = _git("ls-files", "--error-unmatch", "--", *_allowlisted_paths())
    assert result.returncode == 0, result.stderr
