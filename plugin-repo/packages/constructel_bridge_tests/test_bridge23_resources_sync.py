"""Bridge 2.3 (panneau Ressources, lot 2) : synchronisation du catalogue
Constructel sans Qt (fetch injecté) et lecture HTTP plafonnée
(bridge_diagnostic.fetch_bytes)."""
from __future__ import annotations

import io
import socket
import urllib.error
import zipfile

import pytest

from constructel_bridge import bridge_diagnostic as bd
from constructel_bridge import bridge_resources_catalog as cat

BASE = "http://catalogue.invalid/"
NOW = "2026-12-01T14:32:00+01:00"
LATER = "2026-12-02T09:00:00+01:00"

FILES_A = {"processing/a.py": b"x = 1\n", "README.txt": b"a"}
FILES_A2 = {"processing/a.py": b"x = 2\n", "README.txt": b"a"}
FILES_B = {"models/m.model3": b'{"name": "m"}', "svg/s.svg": b"<svg/>"}


def make_zip(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def sha(files: dict) -> str:
    return cat.zip_content_sha256(zipfile.ZipFile(io.BytesIO(make_zip(files))))


SHA_A, SHA_A2, SHA_B = sha(FILES_A), sha(FILES_A2), sha(FILES_B)


def metadata(*sections) -> bytes:
    ids = ",".join(s[0] for s in sections)
    text = f"[general]\ncollections={ids}\n"
    for entry_id, version, digest in sections:
        text += f"[{entry_id}]\nname={entry_id.upper()}\nversion={version}\nsha256={digest}\n"
    return text.encode("utf-8")


class FakeFetch:
    def __init__(self, answers: dict):
        self.answers = answers
        self.urls = []

    def __call__(self, url, timeout, max_bytes):
        self.urls.append(url)
        answer = self.answers.get(url, urllib.error.URLError("absent"))
        if isinstance(answer, BaseException):
            raise answer
        return answer


def server(meta: bytes, **zips) -> FakeFetch:
    answers = {BASE + "metadata.ini": meta}
    for entry_id, data in zips.items():
        answers[BASE + f"collections/{entry_id}.zip"] = data
    return FakeFetch(answers)


def first_sync(root):
    fetch = server(metadata(("a", "1.0.0", SHA_A), ("b", "2.0.0", SHA_B)),
                   a=make_zip(FILES_A), b=make_zip(FILES_B))
    return cat.sync_catalogue(root, BASE, fetch, None, NOW)


# --- fetch_bytes ---------------------------------------------------------------------


class _Response:
    def __init__(self, body: bytes, headers=None):
        self._body = io.BytesIO(body)
        self.headers = headers or {}

    def read(self, size=-1):
        return self._body.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_fetch_bytes_coupe_au_dela_du_plafond(monkeypatch):
    monkeypatch.setattr(bd._DIRECT_OPENER, "open", lambda url, timeout: _Response(b"0123456789"))
    with pytest.raises(ValueError, match="too_large"):
        bd.fetch_bytes("http://x.invalid/", 2.0, 4)
    assert bd.fetch_bytes("http://x.invalid/", 2.0, 10) == b"0123456789"


def test_fetch_bytes_refuse_content_length_trop_grand(monkeypatch):
    class _Huge(_Response):
        def read(self, size=-1):
            raise AssertionError("corps lu malgré Content-Length")

    monkeypatch.setattr(bd._DIRECT_OPENER, "open",
                        lambda url, timeout: _Huge(b"", {"Content-Length": "999999"}))
    with pytest.raises(ValueError, match="too_large"):
        bd.fetch_bytes("http://x.invalid/", 2.0, 1000)


def test_read_url_inchange_pour_le_diagnostic(monkeypatch):
    monkeypatch.setattr(bd._DIRECT_OPENER, "open", lambda url, timeout: _Response("é".encode()))
    assert bd._read_url("http://x.invalid/", bd._Deadline(2.0)) == "é"


# --- sync_catalogue ------------------------------------------------------------------


def test_sync_premiere_lecture_extrait_et_indexe(tmp_path):
    result = first_sync(tmp_path)
    assert not result.offline and result.error == ""
    assert [e.state for e in result.index.entries] == ["ok", "ok"]
    assert [e.local_version for e in result.index.entries] == ["1.0.0", "2.0.0"]
    assert result.index.read_at == NOW and result.index.source_url == BASE
    assert cat.read_index(tmp_path) == result.index and result.keep == {"a": SHA_A, "b": SHA_B}
    assert (tmp_path / "a" / SHA_A[:16] / "processing/a.py").read_bytes() == b"x = 1\n"


def test_sync_sans_changement_ne_retelecharge_pas(tmp_path):
    previous = first_sync(tmp_path).index
    fetch = server(metadata(("a", "1.0.0", SHA_A), ("b", "2.0.0", SHA_B)))
    result = cat.sync_catalogue(tmp_path, BASE, fetch, previous, LATER)
    assert fetch.urls == [BASE + "metadata.ini"]
    assert [e.state for e in result.index.entries] == ["ok", "ok"] and result.index.read_at == LATER


def test_sync_hors_connexion_garde_l_index(tmp_path):
    previous = cat.sync_catalogue(
        tmp_path, BASE, server(metadata(("a", "1.0.0", SHA_A)), a=make_zip(FILES_A)), None, NOW).index
    fetch = FakeFetch({BASE + "metadata.ini": urllib.error.URLError("hors réseau")})
    result = cat.sync_catalogue(tmp_path, BASE, fetch, previous, LATER)
    assert result.offline and result.error and result.index == previous and result.keep == {"a": SHA_A}
    assert cat.read_index(tmp_path) == previous


@pytest.mark.parametrize("answer", [b"\xff\xfe pas de l'utf-8", b"<html>proxy</html>", b"[c]\nname=x\n"])
def test_sync_metadata_illisible_hors_connexion(tmp_path, answer):
    result = cat.sync_catalogue(tmp_path, BASE, FakeFetch({BASE + "metadata.ini": answer}), None, NOW)
    assert result.offline and result.error and result.index is None and result.keep == {}
    assert not (tmp_path / "index.json").exists()


def test_sync_empreinte_non_conforme_garde_version_precedente(tmp_path):
    previous = cat.sync_catalogue(
        tmp_path, BASE, server(metadata(("a", "1.0.0", SHA_A)), a=make_zip(FILES_A)), None, NOW).index
    served = dict(FILES_A2, **{"processing/extra.py": b"hors liste"})
    fetch = server(metadata(("a", "1.1.0", SHA_A2)), a=make_zip(served))
    result = cat.sync_catalogue(tmp_path, BASE, fetch, previous, LATER)
    entry = result.index.entries[0]
    assert (entry.state, entry.reason, entry.local_sha, entry.local_version) == ("kept_previous", "hash", SHA_A, "1.0.0")
    assert entry.entry.sha256 == SHA_A2 and entry.entry.version == "1.1.0"
    assert not (tmp_path / "a" / SHA_A2[:16]).exists()
    assert result.keep == {"a": SHA_A}


def test_sync_empreinte_non_conforme_sans_copie_indisponible(tmp_path):
    served = dict(FILES_A, **{"processing/extra.py": b"hors liste"})
    fetch = server(metadata(("a", "1.0.0", SHA_A)), a=make_zip(served))
    result = cat.sync_catalogue(tmp_path, BASE, fetch, None, NOW)
    entry = result.index.entries[0]
    assert (entry.state, entry.reason, entry.local_sha) == ("unavailable", "hash", None)
    assert result.keep == {} and not (tmp_path / "a").exists()


def test_sync_zip_injoignable_raison_download(tmp_path):
    fetch = server(metadata(("a", "1.0.0", SHA_A)), a=socket.timeout("timed out"))
    entry = cat.sync_catalogue(tmp_path, BASE, fetch, None, NOW).index.entries[0]
    assert (entry.state, entry.reason) == ("unavailable", "download")


@pytest.mark.parametrize("answer, reason", [
    (b"pas un zip", "unsafe"),
    (ValueError("too_large"), "too_large"),
])
def test_sync_raisons_zip_illisible_et_trop_gros(tmp_path, answer, reason):
    fetch = server(metadata(("a", "1.0.0", SHA_A)), a=answer)
    entry = cat.sync_catalogue(tmp_path, BASE, fetch, None, NOW).index.entries[0]
    assert (entry.state, entry.reason) == ("unavailable", reason)


def test_sync_retelecharge_copie_alteree(tmp_path):
    previous = first_sync(tmp_path).index
    (tmp_path / "a" / SHA_A[:16] / "processing/a.py").write_bytes(b"x = 666\n")
    fetch = server(metadata(("a", "1.0.0", SHA_A), ("b", "2.0.0", SHA_B)), a=make_zip(FILES_A))
    result = cat.sync_catalogue(tmp_path, BASE, fetch, previous, LATER)
    assert BASE + "collections/a.zip" in fetch.urls and BASE + "collections/b.zip" not in fetch.urls
    assert result.index.entries[0].state == "ok"
    assert (tmp_path / "a" / SHA_A[:16] / "processing/a.py").read_bytes() == b"x = 1\n"


def test_sync_collection_retiree_disparait(tmp_path):
    previous = first_sync(tmp_path).index
    fetch = server(metadata(("a", "1.0.0", SHA_A)))
    result = cat.sync_catalogue(tmp_path, BASE, fetch, previous, LATER)
    assert [e.entry.id for e in result.index.entries] == ["a"] and result.keep == {"a": SHA_A}


def test_sync_annulee_n_ecrit_rien(tmp_path):
    previous = first_sync(tmp_path).index
    fetch = server(metadata(("a", "1.1.0", SHA_A2)), a=make_zip(FILES_A2))
    result = cat.sync_catalogue(tmp_path, BASE, fetch, previous, LATER, is_cancelled=lambda: True)
    assert result.error == "cancelled" and result.index == previous and not result.offline
    assert cat.read_index(tmp_path) == previous


def test_sync_collection_ecartee_ne_bloque_pas_les_autres(tmp_path):
    meta = metadata(("a", "1.0.0", SHA_A)).replace(b"collections=a", b"collections=../x,a")
    result = cat.sync_catalogue(tmp_path, BASE, server(meta, a=make_zip(FILES_A)), None, NOW)
    assert [e.entry.id for e in result.index.entries] == ["a"]
