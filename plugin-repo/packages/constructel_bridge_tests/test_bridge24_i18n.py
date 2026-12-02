"""Bridge 2.4 (collections) : revue i18n du lot.

- clés du lot en FR / EN / PT avec les mêmes variables {x} ;
- aucun appel tr() à clé dynamique dans les modules Qt du lot ;
- modules de logique sans Qt ni qgis, tous commençant par
  ``from __future__ import annotations``.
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


TRANSLATIONS = _load("bridge24_translations", "i18n/translations.py").TRANSLATIONS

KEYS_24 = [
    "coll.vis_projet_all", "coll.vis_projet_restricted", "coll.vis_qgis", "coll.vis_readers",
    "coll.vis_contributors", "coll.vis_members_unknown", "coll.vis_private",
    # tâche 5 : dialogues
    "coll.add_title",
    "coll.update_title",
    "coll.collection",
    "coll.also_add_to",
    "coll.none",
    "coll.new_inline",
    "coll.resource_name",
    "coll.description",
    "coll.attachments",
    "coll.attach",
    "coll.attach_remove",
    "coll.attach_title",
    "coll.attach_filter",
    "coll.visible_from",
    "coll.visible_unchanged",
    "coll.no_collection",
    "coll.present_in",
    "coll.present_none",
    "coll.cancel",
    "coll.add_button",
    "coll.update_button",
    "coll.new_title",
    "coll.collection_name",
    "coll.projet",
    "coll.projet_none",
    "coll.projet_fixed",
    "coll.share_project",
    "coll.qgis_project",
    "coll.qgis_none",
    "coll.people",
    "coll.role_reader",
    "coll.role_contributor",
    "coll.create_button",
    "coll.conflict_title",
    "coll.conflict_exists",
    "coll.conflict_changed",
    "coll.conflict_update_existing",
    "coll.conflict_other_name",
    "coll.conflict_overwrite",
    "coll.conflict_save_as",
]
MODULES_24 = ["bridge_collections_dialogs.py"]
PURE_MODULES_24 = ["bridge_collections_sql.py", "bridge_collections_store.py", "bridge_resources_publish.py",
                   "bridge_collections_model.py"]


@pytest.mark.parametrize("key", KEYS_24)
def test_cles_24_dans_les_trois_langues_memes_variables(key):
    for lang in ("en", "fr", "pt"):
        assert TRANSLATIONS[lang][key].strip(), (lang, key)
    expected = set(_PLACEHOLDER_RE.findall(TRANSLATIONS["en"][key]))
    for lang in ("fr", "pt"):
        assert set(_PLACEHOLDER_RE.findall(TRANSLATIONS[lang][key])) == expected, (lang, key)


def test_libelles_fr_de_reference():
    fr = TRANSLATIONS["fr"]
    assert fr["coll.vis_projet_restricted"] == "projet métier {code}, personnes choisies"
    assert fr["coll.vis_projet_all"] == "ayants droit {code}"
    assert fr["coll.vis_qgis"] == "projet QGIS {name}"
    assert fr["coll.vis_private"] == "moi seul"
    assert fr["coll.add_title"] == "Ajouter « {name} » à une collection"
    assert fr["coll.update_title"] == "Mettre à jour « {name} »"
    assert fr["coll.visible_from"] == "Visible de : {parts}" and fr["coll.present_in"] == "Présente dans : {names}"
    assert fr["coll.new_inline"] == "+ Nouvelle collection…" and fr["coll.attach"] == "+ Joindre"
    assert fr["coll.also_add_to"] == "Ajouter aussi à :"


@pytest.mark.parametrize("module", MODULES_24)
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


@pytest.mark.parametrize("name", PURE_MODULES_24)
def test_modules_purs_sans_qt_ni_qgis(name):
    imports = _imported_modules(PLUGIN_DIR / name)
    assert not any(m.startswith(("qgis", "PyQt")) or m in ("i18n",) for m in imports), (name, imports)


@pytest.mark.parametrize("name", MODULES_24 + PURE_MODULES_24)
def test_modules_24_commencent_par_future_annotations(name):
    tree = ast.parse((PLUGIN_DIR / name).read_text(encoding="utf-8"))
    first = next(n for n in tree.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)))
    assert isinstance(first, ast.ImportFrom) and first.module == "__future__", name
