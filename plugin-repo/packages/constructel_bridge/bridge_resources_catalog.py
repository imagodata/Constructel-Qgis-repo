"""Catalogue Constructel (panneau Ressources, lot 2) : lecture de metadata.ini,
empreinte de contenu, copie locale vérifiée, index et synchronisation.

Module SANS Qt ni qgis : testable hors de QGIS, appelé depuis une QgsTask.

Empreinte de contenu, recalculée à l'identique de
``resource-repo/package_collection.content_sha256`` :

1. Fichiers = toutes les entrées du zip dont ``is_dir()`` est faux (les
   entrées de répertoire, nom finissant par ``/``, sont exclues).
2. Chemin = ``ZipInfo.filename`` tel que décodé par ``zipfile`` (UTF-8 si le
   drapeau 0x800 est posé, cp437 sinon), sans normalisation Unicode, sans
   changement de casse, sans retrait de ``./``.
3. Tri = ``sorted()`` sur ``str`` (ordre des points de code, sensible à la casse).
4. Pour chaque fichier : ``chemin UTF-8 \\0 taille \\0`` puis les octets
   décompressés ; taille = ``len(octets)``.
5. Empreinte = ``hexdigest()`` minuscule, comparée par égalité de chaînes à
   ``sha256=`` de metadata.ini.
6. Un zip contenant deux entrées de même nom est refusé avant tout calcul
   (``duplicate_entry``).

Copie locale : même calcul sur l'arborescence extraite (chemins POSIX
relatifs), en ignorant tout chemin dont une composante est ``__pycache__``.
"""
from __future__ import annotations

import configparser
import hashlib
import io
import json
import os
import re
import shutil
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Callable

CATALOGUE_URL = os.environ.get("CONSTRUCTEL_RESOURCE_REPO_URL", "http://192.168.160.31:9080/")
if not CATALOGUE_URL.endswith("/"):
    CATALOGUE_URL += "/"

SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
SHA_RE = re.compile(r"[0-9a-f]{64}")

_IGNORED_TREE_PARTS = {"__pycache__"}


class CatalogueError(Exception):
    """Erreur du catalogue ; ``code`` est une clé stable (``bad_zip``,
    ``too_large``, ``unsafe_path``, ``duplicate_entry``, ``hash_mismatch``,
    ``bad_metadata``)."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


@dataclass(frozen=True)
class CatalogueEntry:
    id: str
    name: str
    version: str
    sha256: str
    projets: tuple
    description: str
    qgis_min: str = ""   # qgis_minimum_version de metadata.ini ("" : sans borne)
    qgis_max: str = ""   # qgis_maximum_version


_VERSION_RE = re.compile(r"\s*(\d+)\.(\d+)")


def _major_minor(text: str):
    match = _VERSION_RE.match(text or "")
    return (int(match.group(1)), int(match.group(2))) if match else None


def qgis_version_supported(entry: CatalogueEntry, qgis_version) -> bool:
    """Vrai si *qgis_version* (``Qgis.QGIS_VERSION_INT``, ex. 34400) est dans
    la plage ``qgis_minimum_version`` / ``qgis_maximum_version`` de la
    collection (comparaison majeure.mineure, comme le gestionnaire
    d'extensions) ; borne absente ou illisible, ou version inconnue : vrai."""
    if qgis_version is None:
        return True
    current = (int(qgis_version) // 10000, int(qgis_version) // 100 % 100)
    lowest, highest = _major_minor(entry.qgis_min), _major_minor(entry.qgis_max)
    if lowest is not None and current < lowest:
        return False
    if highest is not None and current > highest:
        return False
    return True


def qgis_range_text(entry: CatalogueEntry) -> str:
    """« 3.44 – 4.99 » pour les libellés."""
    return f"{entry.qgis_min or '…'} – {entry.qgis_max or '…'}"


def _is_safe_id(value: str) -> bool:
    return SAFE_ID.fullmatch(value) is not None and value not in (".", "..")


def parse_metadata(text: str):
    """(entrées, écartées) : entrées dans l'ordre de ``[general] collections``,
    puis ``(id, raison)`` écartés (``unsafe_id``, ``bad_sha``,
    ``missing_section``). Seules les sections portant ``sha256=`` sont des
    collections pour le Bridge ; les autres (SVG, styles) sont ignorées.
    Lève ``CatalogueError("bad_metadata")`` si le fichier ne se lit pas ou n'a
    pas de ``[general]``."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        raise CatalogueError("bad_metadata", str(exc)) from exc
    if not parser.has_section("general"):
        raise CatalogueError("bad_metadata", "[general] missing")
    entries = []
    rejected = []
    seen = set()
    for raw in parser["general"].get("collections", "").split(","):
        entry_id = raw.strip()
        if not entry_id or entry_id in seen:
            continue
        seen.add(entry_id)
        if not _is_safe_id(entry_id):
            rejected.append((entry_id, "unsafe_id"))
            continue
        if not parser.has_section(entry_id):
            rejected.append((entry_id, "missing_section"))
            continue
        section = parser[entry_id]
        if "sha256" not in section:
            continue
        sha = section.get("sha256", "").strip()
        if SHA_RE.fullmatch(sha) is None:
            rejected.append((entry_id, "bad_sha"))
            continue
        projets = tuple(p.strip() for p in section.get("projets", "").split(",") if p.strip())
        entries.append(CatalogueEntry(
            id=entry_id,
            name=section.get("name", "").strip() or entry_id,
            version=section.get("version", "").strip(),
            sha256=sha,
            projets=projets,
            description=section.get("description", "").strip(),
            qgis_min=section.get("qgis_minimum_version", "").strip(),
            qgis_max=section.get("qgis_maximum_version", "").strip(),
        ))
    return entries, rejected


def _digest(items) -> str:
    """items : (chemin, octets) dans l'ordre trié."""
    digest = hashlib.sha256()
    for rel, data in items:
        digest.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0")
        digest.update(data)
    return digest.hexdigest()


def _file_infos(archive: zipfile.ZipFile):
    infos = [info for info in archive.infolist() if not info.is_dir()]
    names = [info.filename for info in infos]
    if len(set(names)) != len(names):
        raise CatalogueError("duplicate_entry")
    return sorted(infos, key=lambda info: info.filename)


def zip_content_sha256(archive: zipfile.ZipFile) -> str:
    """Empreinte de contenu d'un zip (règles 1-6 du module)."""
    infos = _file_infos(archive)
    return _digest((info.filename, archive.read(info)) for info in infos)


def tree_content_sha256(root: Path) -> str:
    """Empreinte de contenu d'une copie extraite (``__pycache__`` ignoré)."""
    root = Path(root)
    files = []
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if _IGNORED_TREE_PARTS.intersection(rel.parts) or not path.is_file():
            continue
        files.append(rel.as_posix())
    return _digest((rel, (root / rel).read_bytes()) for rel in sorted(files))


# --- Copie locale : extraction sûre, index, purge ----------------------------

MAX_ZIP_BYTES = 20 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_ENTRIES = 500

STAGING = ".staging"
INDEX_NAME = "index.json"
INDEX_FORMAT = 1

STATE_OK = "ok"
STATE_KEPT = "kept_previous"
STATE_UNAVAILABLE = "unavailable"
STATES = (STATE_OK, STATE_KEPT, STATE_UNAVAILABLE)
# "load_error" est posé par le fournisseur, jamais écrit dans l'index.
REASONS = ("", "hash", "download", "unsafe", "too_large", "altered", "load_error")

_CHUNK = 65536


def catalogue_root(profile_dir: str) -> Path:
    """<profil QGIS>/constructel_bridge/resources/catalogue"""
    return Path(profile_dir) / "constructel_bridge" / "resources" / "catalogue"


def copy_dir(root: Path, entry_id: str, sha: str) -> Path:
    """Dossier d'une version : ``<root>/<id>/<sha256[:16]>`` (16 caractères :
    limite de 260 caractères des chemins Windows ; l'empreinte complète reste
    dans l'index et est recalculée avant chaque chargement)."""
    return Path(root) / entry_id / sha[:16]


def safe_member_path(name: str):
    """Chemin relatif sûr d'une entrée de zip, ou None : vide, absolu, ``..``,
    composante vide ou ``.``, antislash, ``:`` (lecteur), NUL, ou composante
    ``__pycache__``."""
    if not name or "\\" in name or ":" in name or "\0" in name or name.startswith("/"):
        return None
    parts = name.split("/")
    if any(part in ("", ".", "..") or part in _IGNORED_TREE_PARTS for part in parts):
        return None
    return PurePosixPath(*parts)


def _check_members(archive: zipfile.ZipFile):
    """Contrôles d'avant extraction ; rend [(info, chemin sûr)] des fichiers."""
    if len(archive.infolist()) > MAX_ENTRIES:
        raise CatalogueError("too_large", "entries")
    infos = [info for info in archive.infolist() if not info.is_dir()]
    if sum(info.file_size for info in infos) > MAX_UNCOMPRESSED_BYTES:
        raise CatalogueError("too_large", "uncompressed size")
    members = []
    for info in infos:
        rel = safe_member_path(info.filename)
        if rel is None:
            raise CatalogueError("unsafe_path", info.filename)
        members.append((info, rel))
    names = [info.filename for info, _ in members]
    if len(set(names)) != len(names):
        raise CatalogueError("duplicate_entry")
    # Windows et macOS confondent la casse ; un fichier ne peut pas être un dossier.
    folded = {rel.as_posix().casefold() for _, rel in members}
    if len(folded) != len(members):
        raise CatalogueError("unsafe_path", "case collision")
    parents = {parent.as_posix().casefold() for _, rel in members for parent in rel.parents}
    if folded & parents:
        raise CatalogueError("unsafe_path", "file and folder share a name")
    return members


def _read_member(archive: zipfile.ZipFile, info, budget: list) -> bytes:
    """Octets décompressés, au plus le budget restant (taille déclarée menteuse)."""
    chunks = []
    with archive.open(info) as handle:
        while True:
            chunk = handle.read(_CHUNK)
            if not chunk:
                break
            budget[0] -= len(chunk)
            if budget[0] < 0:
                raise CatalogueError("too_large", "uncompressed size")
            chunks.append(chunk)
    return b"".join(chunks)


def extract_verified(data: bytes, entry: CatalogueEntry, root: Path) -> Path:
    """Contrôle le zip (taille, nombre d'entrées, chemins, doublons, PUIS
    l'empreinte) et seulement alors l'extrait dans ``root/.staging/…`` puis le
    renomme en ``copy_dir(root, id, sha)`` ; rend ce chemin. Rien n'est écrit
    si un contrôle échoue ; le staging est supprimé en cas d'échec."""
    root = Path(root)
    if len(data) > MAX_ZIP_BYTES:
        raise CatalogueError("too_large", "zip size")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError, EOFError, OSError) as exc:
        raise CatalogueError("bad_zip", str(exc)) from exc
    with archive:
        members = _check_members(archive)
        budget = [MAX_UNCOMPRESSED_BYTES]
        try:
            contents = [(rel, _read_member(archive, info, budget)) for info, rel in members]
        except CatalogueError:
            raise
        except (zipfile.BadZipFile, NotImplementedError, ValueError, EOFError, OSError, RuntimeError) as exc:
            raise CatalogueError("bad_zip", str(exc)) from exc  # CRC faux, chiffré, méthode inconnue
    contents.sort(key=lambda item: item[0].as_posix())
    if _digest((rel.as_posix(), body) for rel, body in contents) != entry.sha256:
        raise CatalogueError("hash_mismatch")
    target = copy_dir(root, entry.id, entry.sha256)
    if verified_copy(root, entry.id, entry.sha256) is not None:
        return target
    staging = staging_dir(root)
    try:
        for rel, body in contents:
            path = staging.joinpath(*rel.parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(body)
        # Le système de fichiers peut altérer un nom (point final sous Windows...).
        if tree_content_sha256(staging) != entry.sha256:
            raise CatalogueError("hash_mismatch", "extracted tree")
        if target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staging, target)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    return target


STAGING_NAME_CHARS = 8


def staging_dir(root: Path) -> Path:
    """Dossier d'extraction provisoire, encore absent : ``<root>/.staging/<8
    hexadécimaux>``. Bridge 2.4.2 : jamais plus long que la copie finale
    ``<root>/<id>/<sha256[:16]>`` (``.staging`` + 8 = 16 caractères, quel que
    soit l'identifiant). Avant, ``<id>-<sha[:12]>-<uuid>`` dépassait la copie
    finale de 50 à 85 caractères : sous Windows (260 caractères par chemin),
    un joint qui tenait dans la copie finale échouait à l'écriture et la copie
    locale restait à la version précédente."""
    base = Path(root) / STAGING
    while True:
        candidate = base / uuid.uuid4().hex[:STAGING_NAME_CHARS]
        if not candidate.exists():
            return candidate


def verified_copy(root: Path, entry_id: str, sha: str):
    """``copy_dir(root, id, sha)`` si présent et d'empreinte recalculée égale
    à *sha*, sinon None."""
    if not isinstance(entry_id, str) or not _is_safe_id(entry_id):
        return None
    if not isinstance(sha, str) or SHA_RE.fullmatch(sha) is None:
        return None
    path = copy_dir(root, entry_id, sha)
    try:
        if path.is_dir() and not path.is_symlink() and tree_content_sha256(path) == sha:
            return path
    except OSError:
        pass
    return None


@dataclass(frozen=True)
class IndexEntry:
    entry: CatalogueEntry
    state: str
    reason: str
    local_sha: object  # str | None
    local_version: str


@dataclass(frozen=True)
class CatalogueIndex:
    read_at: str
    source_url: str
    entries: tuple


def _entry_from_json(item):
    if not isinstance(item, dict):
        raise ValueError("collection")
    texts = ("id", "name", "version", "sha256", "description", "state", "reason", "local_version")
    if not all(isinstance(item.get(key), str) for key in texts):
        raise ValueError("text")
    if not _is_safe_id(item["id"]) or SHA_RE.fullmatch(item["sha256"]) is None:
        raise ValueError("id/sha")
    projets = item.get("projets")
    if not isinstance(projets, list) or not all(isinstance(p, str) for p in projets):
        raise ValueError("projets")
    local_sha = item.get("local_sha")
    if local_sha is not None and (not isinstance(local_sha, str) or SHA_RE.fullmatch(local_sha) is None):
        raise ValueError("local_sha")
    if item["state"] not in STATES or item["reason"] not in REASONS:
        raise ValueError("state")
    qgis_min, qgis_max = item.get("qgis_min", ""), item.get("qgis_max", "")  # absents avant la revue finale
    if not isinstance(qgis_min, str) or not isinstance(qgis_max, str):
        raise ValueError("qgis range")
    entry = CatalogueEntry(id=item["id"], name=item["name"], version=item["version"],
                           sha256=item["sha256"], projets=tuple(projets), description=item["description"],
                           qgis_min=qgis_min, qgis_max=qgis_max)
    return IndexEntry(entry, item["state"], item["reason"], local_sha, item["local_version"])


def read_index(root: Path):
    """Index de la dernière lecture réussie, ou None (absent, illisible, autre
    format, entrée invalide). Ne lève jamais."""
    try:
        data = json.loads((Path(root) / INDEX_NAME).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("format") != INDEX_FORMAT:
            return None
        if not isinstance(data.get("read_at"), str) or not isinstance(data.get("source_url"), str):
            return None
        collections = data.get("collections")
        if not isinstance(collections, list):
            return None
        entries = tuple(_entry_from_json(item) for item in collections)
        if len({e.entry.id for e in entries}) != len(entries):
            return None
        return CatalogueIndex(read_at=data["read_at"], source_url=data["source_url"], entries=entries)
    except Exception:  # noqa: BLE001 -- un index illisible vaut « jamais lu »
        return None


def write_index(root: Path, index: CatalogueIndex) -> None:
    """index.json écrit dans index.json.tmp puis renommé (QGIS tué pendant
    l'écriture : l'ancien index reste entier)."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    data = {
        "format": INDEX_FORMAT,
        "read_at": index.read_at,
        "source_url": index.source_url,
        "collections": [
            {
                "id": e.entry.id, "name": e.entry.name, "version": e.entry.version,
                "sha256": e.entry.sha256, "projets": list(e.entry.projets),
                "description": e.entry.description, "qgis_min": e.entry.qgis_min,
                "qgis_max": e.entry.qgis_max, "state": e.state, "reason": e.reason,
                "local_sha": e.local_sha, "local_version": e.local_version,
            }
            for e in index.entries
        ],
    }
    tmp = root / (INDEX_NAME + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, root / INDEX_NAME)


def purge(root: Path, keep: dict) -> None:
    """Supprime les versions hors *keep* (``{id: sha}``) et les collections
    absentes de *keep* ; vide ``.staging/``. Ne touche ni index.json ni rien
    hors de *root* (liens symboliques non suivis). Erreurs ignorées (fichier
    verrouillé sous Windows : repris à la purge suivante)."""
    root = Path(root)
    try:
        children = list(root.iterdir())
    except OSError:
        return
    for child in children:
        try:
            if child.is_symlink() or not child.is_dir():
                continue
            if child.name == STAGING:
                for leftover in list(child.iterdir()):
                    remove_tree(leftover)
                continue
            sha = keep.get(child.name)
            if sha is None:
                remove_tree(child)
                continue
            for version in list(child.iterdir()):
                if version.name != sha[:16]:
                    remove_tree(version)
        except OSError:
            continue


def remove_tree(path: Path) -> None:
    """Supprime un fichier ou une arborescence sans suivre de lien ; erreurs ignorées."""
    try:
        if path.is_symlink() or path.is_file():
            path.unlink()
        else:
            shutil.rmtree(path, ignore_errors=True)
    except OSError:
        pass


_remove = remove_tree  # nom d'avant la 2.4


# --- Synchronisation (fetch injecté, sans Qt) --------------------------------

METADATA_TIMEOUT = 5.0
ZIP_TIMEOUT = 30.0
MAX_METADATA_BYTES = 1024 * 1024

_REASON_BY_CODE = {
    "hash_mismatch": "hash",
    "unsafe_path": "unsafe",
    "duplicate_entry": "unsafe",
    "bad_zip": "unsafe",
    "too_large": "too_large",
}


@dataclass(frozen=True)
class SyncResult:
    index: object  # CatalogueIndex | None
    offline: bool
    error: str
    keep: dict = field(default_factory=dict)


def _keep_of(index) -> dict:
    if index is None:
        return {}
    return {e.entry.id: e.local_sha for e in index.entries if e.local_sha}


def _failure_reason(exc: BaseException) -> str:
    if isinstance(exc, CatalogueError):
        return _REASON_BY_CODE.get(exc.code, "download")
    if isinstance(exc, ValueError) and str(exc) == "too_large":
        return "too_large"  # fetch_bytes : plafond de taille du zip
    return "download"


def sync_catalogue(root: Path, base_url: str, fetch: Callable, previous, now: str,
                   is_cancelled: Callable = lambda: False) -> SyncResult:
    """Lit metadata.ini puis, collection par collection, garde la copie
    vérifiée ou télécharge et extrait le zip. Écrit l'index seulement si la
    lecture va au bout ; ne purge rien (le contrôleur purge après avoir
    rafraîchi le fournisseur). *fetch(url, timeout, max_bytes) -> bytes*."""
    root = Path(root)
    try:
        text = fetch(base_url + "metadata.ini", METADATA_TIMEOUT, MAX_METADATA_BYTES).decode("utf-8")
        entries, _rejected = parse_metadata(text)
    except Exception as exc:  # noqa: BLE001 -- toute erreur = hors connexion
        detail = str(exc) or exc.__class__.__name__
        return SyncResult(previous, offline=True, error=detail, keep=_keep_of(previous))
    previous_by_id = {e.entry.id: e for e in previous.entries} if previous is not None else {}
    new_entries = []
    for entry in entries:
        if is_cancelled():
            return SyncResult(previous, offline=False, error="cancelled", keep=_keep_of(previous))
        if verified_copy(root, entry.id, entry.sha256) is not None:
            new_entries.append(IndexEntry(entry, STATE_OK, "", entry.sha256, entry.version))
            continue
        target = copy_dir(root, entry.id, entry.sha256)
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)  # copie altérée : retéléchargée
        try:
            data = fetch(base_url + "collections/" + entry.id + ".zip", ZIP_TIMEOUT, MAX_ZIP_BYTES)
            extract_verified(data, entry, root)
            new_entries.append(IndexEntry(entry, STATE_OK, "", entry.sha256, entry.version))
            continue
        except Exception as exc:  # noqa: BLE001 -- une collection n'arrête pas les autres
            reason = _failure_reason(exc)
        prev = previous_by_id.get(entry.id)
        if prev is not None and prev.local_sha and verified_copy(root, entry.id, prev.local_sha) is not None:
            new_entries.append(IndexEntry(entry, STATE_KEPT, reason, prev.local_sha, prev.local_version))
        else:
            new_entries.append(IndexEntry(entry, STATE_UNAVAILABLE, reason, None, ""))
    if is_cancelled():
        return SyncResult(previous, offline=False, error="cancelled", keep=_keep_of(previous))
    index = CatalogueIndex(read_at=now, source_url=base_url, entries=tuple(new_entries))
    write_index(root, index)
    return SyncResult(index, offline=False, error="", keep=_keep_of(index))


# --- Planification du chargement (fournisseur Processing) --------------------


def visible_for(entry: CatalogueEntry, projet_codes) -> bool:
    """Filtre ``projets=`` (dock ET fournisseur) : vrai sans identité
    (*projet_codes* None), pour une collection sans ``projets``, ou si un
    projet métier de la session y figure."""
    if projet_codes is None or not entry.projets:
        return True
    return bool(set(entry.projets) & set(projet_codes))


@dataclass(frozen=True)
class CollectionLoad:
    """Bilan du chargement d'une collection par le fournisseur (données
    pures : le modèle du dock le lit sans Qt)."""
    algorithm_ids: tuple
    display_names: tuple
    errors: tuple


@dataclass(frozen=True)
class LoadableCollection:
    entry: CatalogueEntry
    path: Path
    scripts: tuple
    models: tuple
    local_sha: str = ""


def collection_sources(path: Path):
    """(scripts, modèles) chargeables : ``processing/*.py`` et
    ``models/*.model3`` enfants directs, triés. Le reste (README, styles,
    SVG) reste à côté sans être chargé."""
    path = Path(path)

    def children(folder: str, suffix: str):
        directory = path / folder
        if not directory.is_dir():
            return ()
        return tuple(sorted(p for p in directory.iterdir() if p.is_file() and p.suffix == suffix))

    return children("processing", ".py"), children("models", ".model3")


def plan_loading(index, root: Path, projet_codes, qgis_version=None):
    """(collections chargeables, {id: "altered"}) : collections visibles
    (``visible_for``), compatibles avec la version de QGIS
    (``qgis_version_supported``) et dont la copie ``local_sha`` vérifie, dans
    l'ordre de l'index ; celles dont la copie ne vérifie plus sont signalées."""
    plan = []
    altered = {}
    if index is None:
        return plan, altered
    for item in index.entries:
        if not item.local_sha or not visible_for(item.entry, projet_codes):
            continue
        if not qgis_version_supported(item.entry, qgis_version):
            continue
        path = verified_copy(root, item.entry.id, item.local_sha)
        if path is None:
            altered[item.entry.id] = "altered"
            continue
        scripts, models = collection_sources(path)
        plan.append(LoadableCollection(item.entry, path, scripts, models, item.local_sha))
    return plan, altered
