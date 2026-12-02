"""Bridge 2.4 (collections, PR A, tâche 3) : source publiable sans import,
joints aux règles de la base, empreinte, liens fichier -> ressource."""
from __future__ import annotations

import os

import pytest

from constructel_bridge import bridge_resources_publish as pub
from constructel_bridge_tests import fakes24 as f24


def test_empreinte_identique_a_la_base():          # vecteur R2 des recettes 628 / 629
    assert pub.resource_digest({"script.py": b"x = 1\n"}) == "fccd4c87fbd1124cebce6204f06d08b132b3ce507be0aecc76ffc1ced96db7ba"


def test_empreinte_chemins_tries_par_point_de_code():
    files = {"script.py": b"x", "B.svg": b"1", "a.svg": b"2"}
    assert pub.resource_digest(files) == pub.resource_digest(dict(reversed(list(files.items()))))


@pytest.mark.parametrize("text,expected", [
    ("from qgis.core import QgsProcessingAlgorithm\nclass A(QgsProcessingAlgorithm): pass", True),
    ("import qgis.core as c\nclass A(c.QgsProcessingAlgorithm): pass", True),
    ("from qgis.processing import alg\n@alg(name='a', label='A', group='g', group_label='G')\ndef f(i, p, c, f): pass", True),
    ("from qgis import processing\n@processing.alg\ndef f(i, p, c, f): pass", True),
    ("print('x')", False), ("class A(:", False), ("x = '\0'", False)])
def test_script_definit_un_algorithme(text, expected):
    assert pub.script_defines_algorithm(text) is expected


def test_source_depuis_fichier_jamais_importe_ni_lu_si_trop_gros(tmp_path, monkeypatch):
    sentinel = tmp_path / "importe"
    script = tmp_path / "Export_B1.PY"
    script.write_text(f"open({str(sentinel)!r}, 'w').close()\nfrom qgis.core import QgsProcessingAlgorithm\n"
                      "class A(QgsProcessingAlgorithm): pass\n", encoding="utf-8")
    src = pub.source_from_file(str(script))
    assert src.kind == "script" and src.display_name == "Export_B1" and not sentinel.exists()
    assert src.path == str(script) and src.content is None
    big = tmp_path / "gros.py"
    big.write_bytes(b"#" * (pub.MAX_FILE_BYTES + 1))
    opened = []
    real_open = open
    monkeypatch.setattr(pub, "open", lambda p, *a, **k: (opened.append(str(p)), real_open(p, *a, **k))[1],
                        raising=False)
    assert pub.source_from_file(str(big)) is None
    assert str(big) not in opened                      # taille lue par stat, jamais le contenu
    assert pub.source_from_file(str(script)) is not None and str(script) in opened
    monkeypatch.undo()
    (tmp_path / "bin.py").write_bytes(b"\xff\xfe\x00")
    assert pub.source_from_file(str(tmp_path / "bin.py")) is None
    (tmp_path / "m.model3").write_bytes(b"\xef\xbb\xbf \n<!DOCTYPE model>")
    assert pub.source_from_file(str(tmp_path / "m.model3")).kind == "model"
    (tmp_path / "pas_modele.model3").write_bytes(b"{json}")
    assert pub.source_from_file(str(tmp_path / "pas_modele.model3")) is None
    (tmp_path / "x.txt").write_text("from qgis.core import QgsProcessingAlgorithm", encoding="utf-8")
    assert pub.source_from_file(str(tmp_path / "x.txt")) is None
    os.mkdir(tmp_path / "dossier.py")
    assert pub.source_from_file(str(tmp_path / "dossier.py")) is None
    assert pub.source_from_file(str(tmp_path / "absent.py")) is None


@pytest.mark.parametrize("kind,content,problem", [
    ("script", b"", "empty"), ("script", b"x" * (pub.MAX_FILE_BYTES + 1), "too_large"),
    ("script", b"\xff", "not_utf8"), ("model", b"  x", "not_model"), ("model", b"\xef\xbb\xbf<m/>", ""),
    ("script", b"x = 1", "")])
def test_fichier_principal(kind, content, problem):
    assert pub.main_file_problem(kind, content) == problem


def test_chemins_des_joints(tmp_path):
    main = tmp_path / "scripts" / "export.py"
    pairs = pub.attachment_paths(str(main), [str(tmp_path / "scripts" / "style" / "b1.qml"), str(tmp_path / "doc" / "LISEZMOI.md")])
    assert [p for p, _ in pairs] == ["style/b1.qml", "LISEZMOI.md"]
    assert pairs[0][1] == str(tmp_path / "scripts" / "style" / "b1.qml")
    assert [p for p, _ in pub.attachment_paths(None, [str(tmp_path / "a" / "b.svg")])] == ["b.svg"]


@pytest.mark.parametrize("paths,sizes,key", [
    ([f"f{i}.svg" for i in range(21)], [1] * 21, "too_many"), (["../x.svg"], [1], "bad_path"), (["a.exe"], [1], "bad_path"),
    (["con.txt"], [1], "bad_path"), (["a/b/c/d/e.svg"], [1], "bad_path"), (["A.svg", "a.svg"], [1, 1], "duplicate"),
    (["style.svg", "style.svg/a.svg"], [1, 1], "file_dir_clash"), (["script.py/a.svg"], [1], "file_dir_clash"),
    (["b1.qml"], [pub.MAX_FILE_BYTES + 1], "too_large"), (["style/b1.qml"], [10], ""),
    (["x" * 198 + ".md"], [1], "bad_path"), (["x" * 197 + ".md"], [1], ""), (["LISEZMOI.md"], [1], "")])
def test_joints_regles_de_la_base(paths, sizes, key):
    problem = pub.attachments_problem([(p, "/abs/" + p) for p in paths], sizes)
    assert problem[0] == key
    if key and key != "too_many":
        assert problem[1] in paths


def test_nom_par_defaut():
    assert pub.default_name(pub.PublishSource("script", "  Export\tB1 \x07", None, b"")) == "ExportB1"
    assert len(pub.default_name(pub.PublishSource("script", "x" * 150, None, b""))) == 100


def test_liens_et_ressource_deja_publiee(tmp_path):
    links = pub.LinkStore(tmp_path / "links.json")
    links.record(str(tmp_path / "Export_B1.py"), "r1", ("style/b1.qml",))
    assert pub.LinkStore(tmp_path / "links.json").get(str(tmp_path / "Export_B1.py")) == pub.Link("r1", ("style/b1.qml",))
    assert links.path_of("r1") is not None and links.path_of("rX") is None
    src = pub.PublishSource("script", "Export_B1", str(tmp_path / "Export_B1.py"), None)
    mine = [f24.resource_row(id="r2", name="Export_B1", kind="script", is_owner=True)]
    assert pub.find_published(src, mine, links).id == "r2"            # lien perdu -> même nom, même type
    assert pub.find_published(src, [f24.resource_row(id="r1", name="Autre nom", is_owner=True)], links).id == "r1"
    assert pub.find_published(src, [f24.resource_row(id="r3", name="Export_B1", is_owner=False)], links) is None
    assert pub.find_published(src, [f24.resource_row(id="r4", name="Export_B1", kind="model", is_owner=True)],
                              pub.LinkStore(tmp_path / "vide.json")) is None
    links.forget("r1")
    assert pub.LinkStore(tmp_path / "links.json").get(str(tmp_path / "Export_B1.py")) is None
    (tmp_path / "links.json").write_text("{", encoding="utf-8")
    assert pub.LinkStore(tmp_path / "links.json").get(str(tmp_path / "Export_B1.py")) is None


@pytest.mark.parametrize("provider,name,path,ok", [
    ("script", "export_b1", "/w/scripts/x.py", True), ("project", "m", None, True), ("model", "m", "/w/m.model3", True),
    ("native", "buffer", None, False), ("constructel", "export_b1", None, False),
    ("script", "layers_to_atlas", "/w/x.py", False), ("script", "x", "{profile}/resource_sharing/c/x.py", False),
    ("script", "x", "{profile}/constructel_bridge/resources/shared/r1/abc/script.py", False)])
def test_eligibilite(provider, name, path, ok, tmp_path):
    path = path.format(profile=tmp_path) if path else None
    assert pub.algorithm_eligible(provider, name, frozenset({"layers_to_atlas"}), path, str(tmp_path)) is ok


@pytest.mark.parametrize("text", [
    "from qgis.core import QgsProcessingFeatureBasedAlgorithm\nclass A(QgsProcessingFeatureBasedAlgorithm): pass",
    "import qgis.core as c\nclass A(c.QgsProcessingFeatureBasedAlgorithm): pass"])
def test_revue_algorithme_derive(text):
    assert pub.script_defines_algorithm(text) is True


def test_revue_script_avec_bom(tmp_path):
    path = tmp_path / "bom.py"
    path.write_bytes(b"\xef\xbb\xbffrom qgis.core import QgsProcessingAlgorithm\nclass A(QgsProcessingAlgorithm): pass\n")
    assert pub.source_from_file(str(path)) is not None


def test_revue_source_sans_analyse_pour_un_algorithme_deja_charge(tmp_path):
    path = tmp_path / "derive.py"
    path.write_text("from base import MonAlgo\nclass A(MonAlgo): pass\n", encoding="utf-8")
    assert pub.source_from_file(str(path)) is None
    assert pub.source_from_file(str(path), require_algorithm=False).kind == "script"
