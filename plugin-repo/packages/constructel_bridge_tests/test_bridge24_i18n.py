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
    # tâche 6 : contrôleur, messages
    "coll.offline",
    "coll.nominative_required",
    "coll.published",
    "coll.updated",
    "coll.updated_added",
    "coll.choose_other_name",
    "coll.created_partially",
    "coll.step_contributors",
    "coll.step_readers",
    "coll.step_qgis",
    "coll.err_conflict",
    "coll.err_name_taken",
    "coll.err_collection_name_taken",
    "coll.err_gone",
    "coll.err_coll_not_found",
    "coll.err_resource_not_found",
    "coll.err_coll_not_owner",
    "coll.err_not_owner",
    "coll.err_denied",
    "coll.err_not_contributor",
    "coll.err_projet_denied",
    "coll.err_qgis_denied",
    "coll.err_ineligible",
    "coll.err_successor_ineligible",
    "coll.err_bad_path",
    "coll.err_bad_content",
    "coll.err_kind_fixed",
    "coll.err_not_attached",
    "coll.err_bad_name",
    "coll.err_bad_kind",
    "coll.err_projet_fixed",
    "coll.err_invalid",
    "coll.err_too_large",
    "coll.err_too_many_files",
    "coll.err_error",
    "coll.err_main_unreadable",
    "coll.err_main_empty",
    "coll.err_main_too_large",
    "coll.err_main_not_utf8",
    "coll.err_main_not_model",
    "coll.err_att_too_many",
    "coll.err_att_bad_path",
    "coll.err_att_too_large",
    "coll.err_att_duplicate",
    "coll.err_att_clash",
    "coll.err_att_unreadable",
    # tâche 8 : menus contextuels
    "menu.coll_add",
    "menu.coll_update",
    "menu.coll_new",
    "menu.coll_manage",
    "coll.err_unexpected",
    "coll.err_source_unreadable",
    # revue : joints distants
    "coll.err_remote_unreadable",
    # PR B, tâche 11 : dialogue Gérer
    "coll.manage_title",
    "coll.settings",
    "coll.members",
    "coll.members_error",
    "coll.members_add",
    "coll.member_inoperant",
    "coll.member_remove",
    "coll.resources",
    "coll.res_empty",
    "coll.res_unknown",
    "coll.res_version",
    "coll.res_widened",
    "coll.res_update",
    "coll.res_remove",
    "coll.res_ack",
    "coll.save",
    "coll.delete",
    "coll.leave",
    "coll.close",
    "coll.none_visible",
    # PR B, tâche 12 : gestion
    "coll.widen_title",
    "coll.widen_confirm",
    "coll.delete_title",
    "coll.delete_confirm",
    "coll.leave_title",
    "coll.leave_confirm",
    "coll.saved",
    "coll.deleted",
    "coll.left",
    "coll.err_read",
    "coll.update_pick_title",
    "coll.update_pick_filter",
    # revue PR B
    "coll.none_visible_ask",
    "coll.saved_partially",
    # PR C (tâches 15 à 17) : collections, actions, confiance (2.4.2 : clés propres au dock retirées)
    "res.group_mine", "res.state_offline_missing", "res.add_file", "res.add_to_title", "res.added_to", "res.delete_title",
    "res.delete_confirm", "res.delete_confirm_private", "res.deleted", "res.details_author", "res.details_date",
    "res.trust_title", "res.trust_warning", "res.trust_accept", "res.trust_cancel", "res.trust_version_changed",
]
MODULES_24 = ["bridge_collections_dialogs.py", "bridge_collections_manage.py", "bridge_collections.py", "bridge_toolbox_hooks.py",
              "bridge_browser_hooks.py", "bridge_resources_trust.py", "bridge_resources.py", "bridge_collections_text.py"]
PURE_MODULES_24 = ["bridge_collections_sql.py", "bridge_collections_store.py", "bridge_resources_publish.py",
                   "bridge_collections_model.py", "bridge_resources_shared.py", "bridge_resources_model.py"]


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
    assert "login nominatif" in fr["coll.nominative_required"] and "login partagé" in fr["coll.nominative_required"]



def test_libelles_fr_des_collections_et_de_la_confiance():
    fr = TRANSLATIONS["fr"]
    assert fr["res.group_mine"] == "Mes ressources hors collection"
    assert fr["res.trust_warning"] == ("Ce script a été écrit par {author}. Il ne s'exécutera qu'après votre accord "
                                       "pour cette version.")
    assert fr["res.trust_accept"] == "Faire confiance à cette version" and fr["res.trust_cancel"] == "Annuler"


def test_metadata_252_et_changelog_240_complet():
    meta = (PLUGIN_DIR / "metadata.txt").read_text(encoding="utf-8")
    assert "\nversion=2.5.13\n" in meta
    assert "\nchangelog=v2.5.13 - " in meta and "\n    v2.5.12 - " in meta and "\n    v2.5.11 - " in meta and "\n    v2.5.10 - " in meta and "\n    v2.5.9 - " in meta and "\n    v2.5.8 - " in meta and "\n    v2.5.7 - " in meta and "\n    v2.5.6 - " in meta and "\n    v2.5.5 - " in meta and "\n    v2.5.4 - " in meta and "\n    v2.5.3 - " in meta and "\n    v2.5.0 - " in meta
    assert "\n    v2.4.2 - " in meta and "\n    v2.4.1 - " in meta
    assert "\nhasProcessingProvider=yes\n" in meta
    entry = meta[meta.index("    v2.4.0 - "):meta.index("\n    v2.3.1 - ")]
    assert entry.isascii() and "\n" not in entry
    assert entry.startswith("    v2.4.0 - feat(plugin): collections de ressources")
    assert meta.index("    v2.4.0 - ") < meta.index("\n    v2.3.1 - ") < meta.index("\n    v2.3.0 - ")
    for word in ("Ajouter a la collection Bridge", "Mettre a jour dans Bridge", "Nouvelle collection Bridge",
                 "Gerer les collections Bridge", "3.28 a 4.99", "Explorateur", "dock",
                 "projet metier fixe a la creation", "Partager avec tous les ayants droit", "lecteurs et contributeurs",
                 "avertissement", "Quitter la collection", "sans supprimer les ressources",
                 "rattachee au projet QGIS ouvert en tete", "Mes ressources hors collection", "visibilite elargie",
                 "J ai vu", "confiance par version", "copie locale", "hors connexion", "login nominatif",
                 "fonctions masquees",
                 "Cote serveur : migration Farois 629 (apres 628), a deployer avant de publier le Bridge 2.4.0"):
        assert word in entry, word


def test_libelles_des_menus_decision_20():
    expected = {
        "menu.coll_add": ("Ajouter à la collection Bridge…", "Add to Bridge collection…", "Adicionar à coleção Bridge…"),
        "menu.coll_update": ("Mettre à jour dans Bridge…", "Update in Bridge…", "Atualizar no Bridge…"),
        "menu.coll_new": ("Nouvelle collection Bridge…", "New Bridge collection…", "Nova coleção Bridge…"),
        "menu.coll_manage": ("Gérer les collections Bridge…", "Manage Bridge collections…", "Gerir coleções Bridge…"),
    }
    for key, (fr, en, pt) in expected.items():
        assert (TRANSLATIONS["fr"][key], TRANSLATIONS["en"][key], TRANSLATIONS["pt"][key]) == (fr, en, pt)


def test_aucun_message_d_erreur_ne_cite_un_code_serveur():
    for lang in ("en", "fr", "pt"):
        for key, text in TRANSLATIONS[lang].items():
            if key.startswith("coll."):
                assert "42501" not in text and "PRES" not in text and "SQLSTATE" not in text, (lang, key)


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


def test_242_changelog_ascii_une_ligne_et_nomme_les_changements():
    meta = (PLUGIN_DIR / "metadata.txt").read_text(encoding="utf-8")
    # 2.5.0 : l'entrée 2.4.2 devient une ligne de continuation, texte inchangé
    entry = meta[meta.index("\n    v2.4.2 - ") + len("\n    "):meta.index("\n    v2.4.1 - ")]
    assert entry.isascii() and "\n" not in entry
    assert entry.startswith("v2.4.2 - fix(plugin): panneau Ressources Constructel sans dock")
    for word in ("dock Ressources Constructel est retire", "decision du 07/12", "rangees par collection",
                 "Actualiser les ressources", "Ressources a approuver...", "Examiner...", "Supprimer de Bridge...",
                 "Journal des ressources", "260 caracteres", "@alg", "sans algorithme", "source liee",
                 "aucune migration"):
        assert word in entry, word
