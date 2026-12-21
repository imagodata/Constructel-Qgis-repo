"""Appels en base des collections Processing (Farois migration 629), sans Qt
ni QGIS. Patron ``bridge_qgis_store`` : connexion psycopg2 de la session,
curseur fermé après chaque appel, paramètre de délégation jamais passé.

- Lectures : par NOM de colonne (``cursor.description``) ; une colonne
  attendue absente ou une erreur SQL rend une valeur neutre (journal) ; une
  connexion perdue est relevée pour que ``plugin._db_read`` rouvre la
  connexion et rejoue la lecture.
- Écritures : ne lèvent jamais ; rendent un ``CollOutcome`` dont le statut vient
  du HINT (``bridge_collections_sql.HINT_STATUS``), à défaut du SQLSTATE. Le
  texte du serveur n'est destiné qu'au journal.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

from . import bridge_collections_sql as sql
from .bridge_collections_sql import (  # noqa: F401 - réexport des statuts
    NO_COLLECTION_CAPS,
    STATUS_CONFLICT,
    STATUS_DENIED,
    STATUS_ERROR,
    STATUS_GONE,
    STATUS_INELIGIBLE,
    STATUS_INVALID,
    STATUS_MISSING,
    STATUS_NAME_TAKEN,
    STATUS_NOMINATIVE,
    STATUS_NOT_CONTRIBUTOR,
    STATUS_OK,
    STATUS_PROJET_DENIED,
    STATUS_QGIS_DENIED,
    STATUS_SUCCESSOR_INELIGIBLE,
    STATUS_TOO_LARGE,
    CollectionCaps,
)
from .bridge_db_session import is_connection_lost
from .bridge_qgis_store import _binary

_LOG = logging.getLogger(__name__)

Log = Optional[Callable[[str], None]]


# -- Lignes typées --------------------------------------------------------------------------

@dataclass(frozen=True)
class CollectionRow:
    id: str
    name: str
    description: str
    owner: str
    owner_display: Optional[str]
    projet_id: Optional[str]
    projet_code: Optional[str]
    projet_label: Optional[str]
    share_project: bool
    attached_qgis_project: Optional[str]
    version: int
    my_role: Optional[str]
    can_add: bool
    reader_count: Optional[int]
    contributor_count: Optional[int]
    item_count: int
    updated_at: str


@dataclass(frozen=True)
class ItemRow:
    collection_id: str
    resource_id: str
    resource_owner: str
    resource_owner_display: Optional[str]
    added_at: str
    operant: bool
    is_mine: bool
    widened: Optional[bool]


@dataclass(frozen=True)
class SharedResourceRow:
    id: str
    name: str
    kind: str
    description: str
    owner: str
    owner_display: Optional[str]
    version: int
    sha256: str
    updated_at: str
    updated_by_display: Optional[str]
    is_owner: bool
    file_count: int
    total_bytes: int
    updated_by_user_id: Optional[str]
    session_user_id: Optional[str]
    collection_ids: tuple


@dataclass(frozen=True)
class MemberRow:
    username: str
    display_name: Optional[str]
    unit: Optional[str]
    role: str
    operant: bool


@dataclass(frozen=True)
class CollectionsSnapshot:
    collections: tuple
    items: tuple
    resources: tuple


@dataclass(frozen=True)
class FetchResult:
    version: int
    sha256: str
    files: tuple   # ((chemin, octets), ...), fichier principal en tête


@dataclass(frozen=True)
class SaveRequest:
    resource_id: Optional[str]
    name: str
    kind: str
    content: bytes
    description: Optional[str]
    files: tuple            # ((chemin relatif, octets), ...)
    expected_version: Optional[int]
    collection_id: Optional[str]


@dataclass(frozen=True)
class CollOutcome:
    status: str
    value: object = None
    hint: str = ""
    message: str = ""
    detail: str = ""
    count: Optional[int] = None


# -- Conversions ----------------------------------------------------------------------------

def _str(value) -> str:
    return "" if value is None else str(value)


def _opt_str(value) -> Optional[str]:
    return None if value is None else str(value)


def _int(value, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _opt_int(value) -> Optional[int]:
    return None if value is None else _int(value)


def _opt_bool(value) -> Optional[bool]:
    return None if value is None else bool(value)


def _iso(value) -> str:
    if value is None:
        return ""
    iso = getattr(value, "isoformat", None)
    return iso() if callable(iso) else str(value)


def _bytes(value) -> bytes:
    if value is None:
        return b""
    if isinstance(value, memoryview):
        return value.tobytes()
    return bytes(value)


def _uuid_array(value) -> tuple:
    """uuid[] : liste Python, ou littéral texte ``{a,b}`` (psycopg2 n'a pas de
    conversion pour uuid[], comme bridge_nominatif le note)."""
    if value is None:
        return ()
    if isinstance(value, str):
        inner = value.strip()
        if inner.startswith("{") and inner.endswith("}"):
            inner = inner[1:-1]
        return tuple(part.strip().strip('"') for part in inner.split(",") if part.strip())
    return tuple(str(c) for c in value)


def collection_from_dict(d: dict) -> CollectionRow:
    return CollectionRow(
        id=_str(d["id"]), name=_str(d["name"]), description=_str(d["description"]), owner=_str(d["owner"]),
        owner_display=_opt_str(d["owner_display"]), projet_id=_opt_str(d["projet_id"]),
        projet_code=_opt_str(d["projet_code"]), projet_label=_opt_str(d["projet_label"]),
        share_project=bool(d["share_project"]), attached_qgis_project=_opt_str(d["attached_qgis_project"]),
        version=_int(d["version"]), my_role=_opt_str(d["my_role"]), can_add=bool(d["can_add"]),
        reader_count=_opt_int(d["reader_count"]), contributor_count=_opt_int(d["contributor_count"]),
        item_count=_int(d["item_count"]), updated_at=_iso(d["updated_at"]))


def item_from_dict(d: dict) -> ItemRow:
    return ItemRow(
        collection_id=_str(d["collection_id"]), resource_id=_str(d["resource_id"]),
        resource_owner=_str(d["resource_owner"]), resource_owner_display=_opt_str(d["resource_owner_display"]),
        added_at=_iso(d["added_at"]), operant=bool(d["operant"]), is_mine=bool(d["is_mine"]),
        widened=_opt_bool(d["widened"]))


def resource_from_dict(d: dict) -> SharedResourceRow:
    return SharedResourceRow(
        id=_str(d["id"]), name=_str(d["name"]), kind=_str(d["kind"]), description=_str(d["description"]),
        owner=_str(d["owner"]), owner_display=_opt_str(d["owner_display"]), version=_int(d["version"]),
        sha256=_str(d["sha256"]), updated_at=_iso(d["updated_at"]),
        updated_by_display=_opt_str(d["updated_by_display"]), is_owner=bool(d["is_owner"]),
        file_count=_int(d["file_count"]), total_bytes=_int(d["total_bytes"]),
        updated_by_user_id=_opt_str(d["updated_by_user_id"]), session_user_id=_opt_str(d["session_user_id"]),
        collection_ids=_uuid_array(d["collection_ids"]))


def member_from_dict(d: dict) -> MemberRow:
    return MemberRow(_str(d["username"]), _opt_str(d["display_name"]), _opt_str(d["unit"]), _str(d["role"]),
                     bool(d["operant"]))


# -- Exécution ------------------------------------------------------------------------------

class ResourceFetchError(Exception):
    """Contenu indisponible : conserver la copie précédente, sans le confondre
    avec une ressource qui a disparu de la lecture."""


class MissingColumn(Exception):
    """Colonne attendue absente du résultat (contrat de la base changé)."""


def _report(log: Log, message: str) -> None:
    _LOG.warning(message)
    if log is not None:
        try:
            log(message)
        except Exception:  # noqa: BLE001 - le journal ne fait jamais échouer
            pass


def _rows(conn, query: str, params=None, columns: Sequence[str] = ()) -> List[dict]:
    """Lignes en dicts (noms de ``cursor.description``) ; une colonne de
    *columns* absente lève ``MissingColumn``. Curseur toujours fermé."""
    cur = conn.cursor()
    try:
        cur.execute(query, params)
        rows = cur.fetchall() or []
        description = cur.description
    finally:
        try:
            cur.close()
        except Exception:  # noqa: BLE001
            pass
    if not rows:
        return []
    names = [col[0] if isinstance(col, (tuple, list)) else getattr(col, "name", str(col))
             for col in (description or ())]
    for column in columns:
        if column not in names:
            raise MissingColumn(f"colonne {column} absente")
    return [dict(zip(names, row)) for row in rows]


def _read(conn, what: str, query: str, params, columns, log: Log):
    """Lecture ; connexion perdue relevée, autre erreur -> None + journal."""
    try:
        return _rows(conn, query, params, columns)
    except Exception as exc:  # noqa: BLE001
        if not isinstance(exc, MissingColumn) and is_connection_lost(exc, conn):
            raise
        _report(log, f"Collections Processing : lecture {what} impossible : {exc}")
        return None


def read_caps(conn, log: Log = None) -> CollectionCaps:
    cur = conn.cursor()
    try:
        cur.execute(sql.DETECT_QUERY, sql.detect_params())
        rows = cur.fetchall()
    except Exception as exc:  # noqa: BLE001
        if is_connection_lost(exc, conn):
            raise
        _report(log, f"Collections Processing : capacités indisponibles : {exc}")
        return NO_COLLECTION_CAPS
    finally:
        try:
            cur.close()
        except Exception:  # noqa: BLE001
            pass
    return sql.parse_caps(rows)


def read_snapshot(conn, log: Log = None) -> Optional[CollectionsSnapshot]:
    collections = _read(conn, "des collections", sql.COLLECTIONS_QUERY, None, sql.COLLECTION_COLUMNS, log)
    if collections is None:
        return None
    items = _read(conn, "des ressources des collections", sql.ITEMS_QUERY, None, sql.ITEM_COLUMNS, log)
    if items is None:
        return None
    resources = _read(conn, "des ressources", sql.RESOURCES_QUERY, None, sql.RESOURCE_COLUMNS, log)
    if resources is None:
        return None
    try:
        return CollectionsSnapshot(tuple(collection_from_dict(d) for d in collections),
                                   tuple(item_from_dict(d) for d in items),
                                   tuple(resource_from_dict(d) for d in resources))
    except Exception as exc:  # noqa: BLE001 - valeur illisible
        _report(log, f"Collections Processing : lignes illisibles : {exc}")
        return None


def fetch_resource(conn, resource_id: str, log: Log = None) -> Optional[FetchResult]:
    rows = _read(conn, f"du contenu de {resource_id}", sql.FETCH_QUERY, (resource_id,), sql.FETCH_COLUMNS, log)
    if rows is None:
        raise ResourceFetchError(f"contenu de {resource_id} indisponible")
    if not rows:
        return None
    first = rows[0]
    files = [(_str(d["path"]), _bytes(d["content"])) for d in rows]
    main = [f for f in files if "/" not in f[0] and f[0] in ("script.py", "model.model3")]
    others = sorted((f for f in files if f not in main), key=lambda f: f[0])
    return FetchResult(_int(first["version"]), _str(first["sha256"]), tuple(main + others))


def members_list(conn, collection_id: str, log: Log = None) -> Optional[list]:
    rows = _read(conn, f"des membres de {collection_id}", sql.MEMBERS_LIST_QUERY, (collection_id,),
                 sql.MEMBER_COLUMNS, log)
    if rows is None:
        return None
    return [member_from_dict(d) for d in rows]


# -- Classement des refus -------------------------------------------------------------------

_DETAIL_ID_VERSION = re.compile(r"id\s+([0-9a-fA-F-]{36}),\s*version\s+(\d+)")
_INT_RE = re.compile(r"\d+")


def _diag(exc: BaseException, *names: str) -> str:
    diag = getattr(exc, "diag", None)
    for name in names:
        value = getattr(diag, name, None) if diag is not None else None
        if value:
            return str(value)
    return ""


def classify(exc: BaseException) -> CollOutcome:
    code = getattr(exc, "pgcode", None)
    hint = _diag(exc, "message_hint", "hint").strip()
    message = _diag(exc, "message_primary")
    if not message:
        text = str(exc).strip()
        message = text.splitlines()[0] if text else ""
    detail = _diag(exc, "message_detail")
    status = sql.HINT_STATUS.get(hint)
    if status is None:
        if code == "FP409":
            status = STATUS_CONFLICT
        elif code == "22023":
            status = STATUS_INVALID
        elif code == "42501":
            # sans HINT : droit EXECUTE retiré (publication suspendue, Farois mig 670)
            status = sql.STATUS_PRIVILEGE if not hint else STATUS_DENIED
        else:
            status = STATUS_ERROR
    value = None
    count = None
    if status == STATUS_NAME_TAKEN:
        found = _DETAIL_ID_VERSION.search(detail or "")
        if found:
            value = (found.group(1), int(found.group(2)))
    elif status == STATUS_INELIGIBLE:
        numbers = _INT_RE.findall(message or "")
        count = int(numbers[-1]) if numbers else None
    return CollOutcome(status, value=value, hint=hint, message=message or "", detail=detail, count=count)


# -- Écritures ------------------------------------------------------------------------------

def _write(conn, what: str, query: str, params, log: Log = None, columns: Sequence[str] = ()):
    """(CollOutcome ok avec la première ligne en dict ou None) ; refus classé."""
    try:
        rows = _rows(conn, query, params, columns)
    except Exception as exc:  # noqa: BLE001 - une écriture ne lève jamais
        outcome = classify(exc)
        _report(log, f"Collections Processing : {what} refusé ({outcome.status}, {outcome.hint or '-'}) : "
                     f"{outcome.message} {outcome.detail}".rstrip())
        return outcome, None
    return CollOutcome(STATUS_OK), (rows[0] if rows else None)


def _scalar(row) -> object:
    if not row:
        return None
    return next(iter(row.values()))


def save_resource(conn, request: SaveRequest, log: Log = None) -> CollOutcome:
    params = (request.resource_id, request.name, request.kind, _binary(request.content), request.description,
              [path for path, _data in request.files], [_binary(data) for _path, data in request.files],
              request.expected_version, request.collection_id)
    outcome, row = _write(conn, f"enregistrement de « {request.name} »", sql.SAVE_QUERY, params, log,
                          sql.SAVE_COLUMNS)
    if outcome.status != STATUS_OK:
        return outcome
    if not row:
        return CollOutcome(STATUS_ERROR, message="aucune ligne")
    return CollOutcome(STATUS_OK, value=(_str(row["saved_id"]), _int(row["saved_version"]),
                                         _str(row["saved_sha256"])))


def _call(conn, what: str, query: str, params, log: Log = None) -> CollOutcome:
    outcome, row = _write(conn, what, query, params, log)
    if outcome.status != STATUS_OK:
        return outcome
    return CollOutcome(STATUS_OK, value=_scalar(row))


def delete_resource(conn, resource_id: str, log: Log = None) -> CollOutcome:
    return _call(conn, f"suppression de la ressource {resource_id}", sql.DELETE_RESOURCE_QUERY, (resource_id,), log)


def create_collection(conn, name: str, description: Optional[str], projet_id: Optional[str],
                      share_project: bool, log: Log = None) -> CollOutcome:
    outcome, row = _write(conn, f"création de la collection « {name} »", sql.CREATE_QUERY,
                          (name, description, projet_id, bool(share_project)), log, sql.CREATE_COLUMNS)
    if outcome.status != STATUS_OK:
        return outcome
    if not row:
        return CollOutcome(STATUS_ERROR, message="aucune ligne")
    return CollOutcome(STATUS_OK, value=(_str(row["collection_id"]), _int(row["collection_version"])))


def update_collection(conn, collection_id: str, name: str, description: Optional[str],
                      expected_version: int, log: Log = None) -> CollOutcome:
    outcome = _call(conn, f"modification de la collection {collection_id}", sql.UPDATE_QUERY,
                    (collection_id, name, description, expected_version), log)
    if outcome.status == STATUS_OK:
        return CollOutcome(STATUS_OK, value=_opt_int(outcome.value))
    return outcome


def set_share_project(conn, collection_id: str, flag: bool, log: Log = None) -> CollOutcome:
    return _call(conn, f"partage aux ayants droit de {collection_id}", sql.SET_SHARE_PROJECT_QUERY,
                 (collection_id, bool(flag)), log)


def set_qgis_project(conn, collection_id: str, name_or_none: Optional[str], log: Log = None) -> CollOutcome:
    return _call(conn, f"rattachement au projet QGIS de {collection_id}", sql.SET_QGIS_PROJECT_QUERY,
                 (collection_id, name_or_none), log)


def delete_collection(conn, collection_id: str, log: Log = None) -> CollOutcome:
    return _call(conn, f"suppression de la collection {collection_id}", sql.DELETE_COLLECTION_QUERY,
                 (collection_id,), log)


def members_set(conn, collection_id: str, logins: Sequence[str], role: str, log: Log = None) -> CollOutcome:
    return _call(conn, f"membres ({role}) de {collection_id}", sql.MEMBERS_SET_QUERY,
                 (collection_id, list(logins), role), log)


def members_remove(conn, collection_id: str, logins: Sequence[str], log: Log = None) -> CollOutcome:
    return _call(conn, f"retrait de membres de {collection_id}", sql.MEMBERS_REMOVE_QUERY,
                 (collection_id, list(logins)), log)


def leave(conn, collection_id: str, log: Log = None) -> CollOutcome:
    return _call(conn, f"départ de la collection {collection_id}", sql.LEAVE_QUERY, (collection_id,), log)


def item_add(conn, collection_id: str, resource_id: str, log: Log = None) -> CollOutcome:
    return _call(conn, f"ajout de {resource_id} à {collection_id}", sql.ITEM_ADD_QUERY,
                 (collection_id, resource_id), log)


def item_remove(conn, collection_id: str, resource_id: str, log: Log = None) -> CollOutcome:
    return _call(conn, f"retrait de {resource_id} de {collection_id}", sql.ITEM_REMOVE_QUERY,
                 (collection_id, resource_id), log)


def item_acknowledge(conn, collection_id: str, resource_id: str, log: Log = None) -> CollOutcome:
    return _call(conn, f"« J'ai vu » sur {resource_id} dans {collection_id}", sql.ITEM_ACK_QUERY,
                 (collection_id, resource_id), log)


def apply_steps(conn, steps: Sequence[Tuple[Callable, tuple]], log: Log = None) -> CollOutcome:
    """Exécute les étapes ``(fonction, arguments)`` dans l'ordre ; arrêt au
    premier refus (value = nombre d'étapes réussies, statut et HINT du refus)."""
    done = 0
    for function, args in steps:
        outcome = function(conn, *args, log=log)
        if outcome.status != STATUS_OK:
            return CollOutcome(outcome.status, value=done, hint=outcome.hint, message=outcome.message,
                               detail=outcome.detail, count=outcome.count)
        done += 1
    return CollOutcome(STATUS_OK, value=done)
