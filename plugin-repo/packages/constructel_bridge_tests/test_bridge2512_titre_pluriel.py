"""Bridge 2.5.12 : titre de QGIS pendant l'ouverture d'un projet, textes au singulier."""
from __future__ import annotations

import ntpath
import os
from pathlib import Path

import pytest

from constructel_bridge import bridge_project_archive as archive
from constructel_bridge import bridge_qgis_store as store
from constructel_bridge_tests.test_bridge18_layers import _nominal_plugin, _XmlCursor
from constructel_bridge_tests.test_bridge21_dialogs import ALICE, _share, dlg  # noqa: F401
from constructel_bridge_tests.test_bridge21_projects_page import page_mod, qrow  # noqa: F401


@pytest.mark.parametrize(("name", "stem"), [
    ("Mon secteur", "Mon secteur"),
    ("Été à Évere v1.2", "Été à Évere v1.2"),
    ("POP 03/04 : relevé ?", "POP 03_04 _ relevé _"),
    ("..\\..\\x", ".._.._x"),
    ("CON", "_CON"),
    ("nul.txt", "_nul.txt"),
    ("Fin. ", "Fin"),
    ("...", "projet"),
    ("", "projet"),
])
def test_file_stem_stays_close_to_the_project_name(name, stem):
    assert archive.project_file_stem(name) == stem
    assert ntpath.basename(stem) == stem


def test_file_stem_is_short_enough_for_windows():
    stem = archive.project_file_stem("a" * 79 + " " + "b" * 300)
    assert stem == "a" * 79


def test_named_file_is_removed_even_after_an_error():
    with pytest.raises(RuntimeError):
        with archive.named_project_file("Mon secteur", "<qgis>é</qgis>") as path:
            assert Path(path).read_text(encoding="utf-8") == "<qgis>é</qgis>"
            raise RuntimeError
    assert not os.path.exists(os.path.dirname(path))


def test_project_is_read_from_a_file_that_bears_its_name(bp18, monkeypatch, tmp_path):
    class Project:
        path = None

        def read(self, path):
            self.path = path
            return False

    plugin = _nominal_plugin(bp18, monkeypatch, tmp_path)
    plugin._conn = type("C", (), {"cursor": lambda self: _XmlCursor("<qgis></qgis>"), "closed": False})()
    project = Project()
    assert plugin._read_and_clean_project(project, "wyre", "Mon secteur") is False
    assert os.path.basename(project.path) == "Mon secteur.qgs"
    assert not os.path.exists(project.path)


@pytest.mark.parametrize(("count", "key"), [(1, "qgis.badge_shared_one"), (2, "qgis.badge_shared")])
def test_shared_badge_agrees_with_the_count(page_mod, count, key):  # noqa: F811
    page = page_mod.ProjectsPage.__new__(page_mod.ProjectsPage)
    text = page._mine_detail(qrow("Vue", is_owner=True, share_count=count))
    assert text == page_mod.tr(key, count=count)


def test_refused_share_after_a_save_agrees_with_the_count(page_mod):  # noqa: F811
    out = store.StoreOutcome(store.STATUS_OK, value=1, message="ineligible", count=1)
    assert page_mod.ProjectsPage.save_feedback(out, "Vue") == page_mod.tr("save.share_refused_one")


@pytest.mark.parametrize(("count", "key"), [(1, "share.ineligible_one"), (2, "share.ineligible")])
def test_refused_share_in_the_dialog_agrees_with_the_count(dlg, count, key):  # noqa: F811
    dialog = _share(dlg, outcomes=(store.StoreOutcome(store.STATUS_INELIGIBLE, count=count),))
    dialog.picker.choose(ALICE)
    dialog.apply()
    assert dialog.message_label.text().startswith(dlg.tr(key, count=count))


@pytest.mark.parametrize(("lang", "text"), [
    ("fr", "partagé avec 1 personne"), ("en", "shared with 1 person"), ("pt", "partilhado com 1 pessoa")])
def test_singular_texts(bp18, lang, text):
    from constructel_bridge.i18n.translations import TRANSLATIONS

    assert TRANSLATIONS[lang]["qgis.badge_shared_one"] == text
