"""Bridge 2.3 (panneau Ressources, lot 2, tâche 8) : revue i18n et version 2.3.0.

- clés du panneau Ressources en FR / EN / PT avec les mêmes variables {x} ;
- aucun appel tr() à clé dynamique dans les modules Qt du lot ;
- modules de logique sans Qt ni qgis ;
- metadata.txt en version 2.3.0, entrée de changelog ASCII sur une ligne.
"""
from __future__ import annotations

import ast
import importlib.util
import re
from pathlib import Path

import pytest

PLUGIN_DIR = Path(__file__).resolve().parent.parent / "constructel_bridge"
_PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)\}")


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, PLUGIN_DIR / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TRANSLATIONS = _load("bridge23_translations", "i18n/translations.py").TRANSLATIONS

KEYS_23 = [
    "menu.resources", "res.dock_title", "res.refresh", "res.search", "res.empty_search", "res.group_catalogue",
    "res.status_read", "res.status_offline", "res.status_syncing", "res.status_never", "res.state_ok",
    "res.state_kept_hash", "res.state_kept_download", "res.state_unavailable_hash",
    "res.state_unavailable_download", "res.state_unavailable_altered", "res.state_load_error", "res.duplicate",
    "res.duplicate_help_rs", "res.duplicate_help_folder", "res.run", "res.more", "res.view_code", "res.details",
    "res.details_title", "res.details_version", "res.details_sha", "res.details_source", "res.details_copy",
    "res.details_algorithms", "res.details_files", "res.details_binary", "res.kind_script", "res.kind_model",
    "res.missing_algorithms", "res.processing_unavailable", "res.state_qgis_version",
]
MODULES_23 = ["bridge_resources.py", "bridge_resources_dock.py", "bridge_resources_provider.py"]
PURE_MODULES_23 = ["bridge_resources_catalog.py", "bridge_resources_model.py"]


@pytest.mark.parametrize("key", KEYS_23)
def test_cles_23_dans_les_trois_langues_memes_variables(key):
    for lang in ("en", "fr", "pt"):
        assert TRANSLATIONS[lang][key].strip(), (lang, key)
    expected = set(_PLACEHOLDER_RE.findall(TRANSLATIONS["en"][key]))
    for lang in ("fr", "pt"):
        assert set(_PLACEHOLDER_RE.findall(TRANSLATIONS[lang][key])) == expected, (lang, key)


def test_libelles_fr_de_reference():
    fr = TRANSLATIONS["fr"]
    assert fr["res.dock_title"] == fr["menu.resources"] == "Ressources Constructel"
    assert fr["res.refresh"] == "Relire le catalogue" and fr["res.search"] == "Rechercher…"
    assert fr["res.group_catalogue"] == "Catalogue Constructel"
    assert fr["res.status_read"] == "Catalogue lu le {date}"
    assert fr["res.status_offline"] == "Hors connexion · copie du {date}"
    assert fr["res.status_syncing"] == "Lecture du catalogue…"
    assert fr["res.status_never"] == "Catalogue jamais lu : vérifiez l'accès au réseau Constructel puis relisez."
    assert fr["res.state_ok"] == "À jour"
    assert fr["res.state_kept_hash"] == "Mise à jour refusée (empreinte non conforme) : version {version} conservée"
    assert fr["res.state_unavailable_altered"] == "Indisponible : copie locale modifiée, relisez le catalogue"


@pytest.mark.parametrize("module", MODULES_23)
def test_aucune_cle_tr_dynamique(module):
    for node in ast.walk(ast.parse((PLUGIN_DIR / module).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "tr":
            first = node.args[0] if node.args else None
            assert isinstance(first, ast.Constant) and isinstance(first.value, str), (module, node.lineno)


def _imported_modules(path: Path) -> set:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    return names


def test_modules_purs_sans_qt_ni_qgis():
    for name in PURE_MODULES_23:
        imports = _imported_modules(PLUGIN_DIR / name)
        assert not any(m.startswith(("qgis", "PyQt")) for m in imports), (name, imports)


@pytest.mark.parametrize("name", MODULES_23 + PURE_MODULES_23)
def test_modules_23_commencent_par_future_annotations(name):
    tree = ast.parse((PLUGIN_DIR / name).read_text(encoding="utf-8"))
    first = next(n for n in tree.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)))
    assert isinstance(first, ast.ImportFrom) and first.module == "__future__", name


def test_metadata_230_changelog_ascii():
    meta = (PLUGIN_DIR / "metadata.txt").read_text(encoding="utf-8")
    assert "\nversion=2.3.0\n" in meta
    entry = meta[meta.index("changelog=v2.3.0 - "):meta.index("\n    v2.2.1 - ")]
    assert entry.isascii() and "\n" not in entry
    assert entry.startswith("changelog=v2.3.0 - feat(plugin): panneau Ressources Constructel")
    for word in ("Processing", "constructel:", "hors connexion", "sha256", "Resource Sharing", "projets=", "9080"):
        assert word in entry, word
