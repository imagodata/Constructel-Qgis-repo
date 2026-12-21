"""Collections de ressources Processing (Farois migration 629) : TOUS les noms
SQL lus ou appelés par le Bridge, sans Qt ni QGIS.

Aucun autre module du plugin n'écrit un nom de fonction ``fn_processing_*`` ni
un code ``PRES_*`` : si la base change un nom, un paramètre ou une colonne,
seul ce module change (les lectures se font par nom de colonne).

- Détection : une requête sur pg_catalog (jamais d'erreur de droit) ; la
  signature officielle de la 629 (``to_regprocedure`` de
  ``projet.fn_processing_collections_visible(uuid)``) ET le droit EXECUTE sur
  chaque fonction requise. Base 628 seule ou plus ancienne : aucune capacité,
  aucune requête ``fn_processing_*``.
- Le paramètre de délégation ``p_as_user`` n'est JAMAIS passé.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

SCHEMA = "projet"

FN = {
    "collections_visible": "fn_processing_collections_visible",
    "collection_items": "fn_processing_collection_items",
    "resources_visible": "fn_processing_resources_visible",
    "resource_fetch": "fn_processing_resource_fetch",
    "resource_save": "fn_processing_resource_save",
    "resource_delete": "fn_processing_resource_delete",
    "collection_create": "fn_processing_collection_create",
    "collection_update": "fn_processing_collection_update",
    "collection_set_share_project": "fn_processing_collection_set_share_project",
    "collection_set_qgis_project": "fn_processing_collection_set_qgis_project",
    "collection_delete": "fn_processing_collection_delete",
    "members_set": "fn_processing_collection_members_set",
    "members_remove": "fn_processing_collection_members_remove",
    "members_list": "fn_processing_collection_members_list",
    "collection_leave": "fn_processing_collection_leave",
    "item_add": "fn_processing_collection_item_add",
    "item_remove": "fn_processing_collection_item_remove",
    "item_acknowledge": "fn_processing_collection_item_acknowledge",
}

REQUIRED_READ = ("collections_visible", "collection_items", "resources_visible", "resource_fetch")
REQUIRED_PUBLISH = REQUIRED_READ + ("resource_save", "collection_create")
REQUIRED_MANAGE = tuple(FN)
# 2.5.4 : retrait seul (publication suspendue, Farois mig 670 : EXECUTE retiré
# sur resource_save, collection_create/update, item_add, set_share_project,
# set_qgis_project, members_set ; le retrait et « J'ai vu » restent permis).
REQUIRED_WITHDRAW = REQUIRED_READ + ("resource_delete", "collection_delete", "members_list", "members_remove",
                                     "collection_leave", "item_remove", "item_acknowledge")


@dataclass(frozen=True)
class CollectionCaps:
    read: bool = False
    publish: bool = False
    manage: bool = False
    withdraw: bool = False   # 2.5.4 : supprimer / retirer / quitter sans pouvoir publier


NO_COLLECTION_CAPS = CollectionCaps()

# Détection officielle de la 629 (PR Farois #1567) ; nom passé en paramètre.
DETECT_SIGNATURE = f"{SCHEMA}.{FN['collections_visible']}(uuid)"

DETECT_QUERY = (
    "SELECT /* bridge:collections_caps */ 's' AS kind, 'signature' AS name, "
    "(pg_catalog.to_regprocedure(%s) IS NOT NULL) AS allowed "
    "UNION ALL "
    "SELECT 'f', p.proname::text, "
    "bool_or(pg_catalog.has_schema_privilege(n.oid, 'USAGE') "
    "AND pg_catalog.has_function_privilege(p.oid, 'EXECUTE')) "
    "FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace "
    "WHERE n.nspname = 'projet' AND p.proname = ANY(%s) "
    "GROUP BY p.proname"
)


def detect_params() -> tuple:
    return (DETECT_SIGNATURE, list(FN.values()))


def parse_caps(rows: Iterable[tuple]) -> CollectionCaps:
    """Un drapeau n'est vrai que si la signature 629 est présente et que
    toutes ses fonctions requises existent et sont exécutables."""
    allowed = set()
    signature = False
    for row in rows or ():
        try:
            kind, name, ok = row[0], row[1], row[2]
        except (TypeError, IndexError):
            continue
        if kind == "s":
            signature = bool(ok)
        elif kind == "f" and ok:
            allowed.add(name)
    if not signature:
        return NO_COLLECTION_CAPS

    def has(keys) -> bool:
        return all(FN[k] in allowed for k in keys)

    read = has(REQUIRED_READ)
    return CollectionCaps(read=read, publish=read and has(REQUIRED_PUBLISH),
                          manage=read and has(REQUIRED_MANAGE), withdraw=read and has(REQUIRED_WITHDRAW))


def _q(key: str) -> str:
    return f"{SCHEMA}.{FN[key]}"


# -- Lectures ------------------------------------------------------------------------------
COLLECTIONS_QUERY = f"SELECT * FROM {_q('collections_visible')}()"
ITEMS_QUERY = f"SELECT * FROM {_q('collection_items')}()"
RESOURCES_QUERY = f"SELECT * FROM {_q('resources_visible')}()"
FETCH_QUERY = f"SELECT * FROM {_q('resource_fetch')}(%s::uuid)"
MEMBERS_LIST_QUERY = f"SELECT * FROM {_q('members_list')}(%s::uuid)"

# -- Écritures (ordre des paramètres du contrat 629) ----------------------------------------
SAVE_QUERY = (f"SELECT * FROM {_q('resource_save')}(%s::uuid, %s::text, %s::text, %s::bytea, %s::text, "
              "%s::text[], %s::bytea[], %s::integer, %s::uuid)")
DELETE_RESOURCE_QUERY = f"SELECT {_q('resource_delete')}(%s::uuid)"
CREATE_QUERY = f"SELECT * FROM {_q('collection_create')}(%s::text, %s::text, %s::uuid, %s::boolean)"
UPDATE_QUERY = f"SELECT {_q('collection_update')}(%s::uuid, %s::text, %s::text, %s::integer)"
SET_SHARE_PROJECT_QUERY = f"SELECT {_q('collection_set_share_project')}(%s::uuid, %s::boolean)"
SET_QGIS_PROJECT_QUERY = f"SELECT {_q('collection_set_qgis_project')}(%s::uuid, %s::text)"
DELETE_COLLECTION_QUERY = f"SELECT {_q('collection_delete')}(%s::uuid)"
MEMBERS_SET_QUERY = f"SELECT {_q('members_set')}(%s::uuid, %s::text[], %s::text)"
MEMBERS_REMOVE_QUERY = f"SELECT {_q('members_remove')}(%s::uuid, %s::text[])"
LEAVE_QUERY = f"SELECT {_q('collection_leave')}(%s::uuid)"
ITEM_ADD_QUERY = f"SELECT {_q('item_add')}(%s::uuid, %s::uuid)"
ITEM_REMOVE_QUERY = f"SELECT {_q('item_remove')}(%s::uuid, %s::uuid)"
ITEM_ACK_QUERY = f"SELECT {_q('item_acknowledge')}(%s::uuid, %s::uuid)"

# -- Colonnes attendues (RETURNS TABLE du contrat) ------------------------------------------
COLLECTION_COLUMNS = ("id", "name", "description", "owner", "owner_display", "projet_id", "projet_code",
                      "projet_label", "share_project", "attached_qgis_project", "version", "updated_at",
                      "my_role", "can_add", "reader_count", "contributor_count", "item_count")
ITEM_COLUMNS = ("collection_id", "resource_id", "resource_owner", "resource_owner_display", "added_at",
                "operant", "is_mine", "widened")
RESOURCE_COLUMNS = ("id", "name", "kind", "description", "owner", "owner_display", "version", "sha256",
                    "updated_at", "updated_by_display", "is_owner", "file_count", "total_bytes",
                    "updated_by_user_id", "session_user_id", "collection_ids")
FETCH_COLUMNS = ("version", "sha256", "path", "content")
MEMBER_COLUMNS = ("username", "display_name", "unit", "role", "operant")
SAVE_COLUMNS = ("saved_id", "saved_version", "saved_sha256")
CREATE_COLUMNS = ("collection_id", "collection_version")

ROLE_OWNER = "owner"
ROLE_READER = "reader"
ROLE_CONTRIBUTOR = "contributor"
MAX_LOGINS_PER_CALL = 20

# -- Refus : HINT -> statut ----------------------------------------------------------------
STATUS_OK = "ok"
STATUS_MISSING = "missing"
STATUS_ERROR = "error"
STATUS_CONFLICT = "conflict"
STATUS_NAME_TAKEN = "name_taken"
STATUS_GONE = "gone"
STATUS_DENIED = "denied"
STATUS_NOT_CONTRIBUTOR = "not_contributor"
STATUS_PROJET_DENIED = "projet_denied"
STATUS_QGIS_DENIED = "qgis_denied"
STATUS_INELIGIBLE = "ineligible"
STATUS_SUCCESSOR_INELIGIBLE = "successor_ineligible"
STATUS_INVALID = "invalid"
STATUS_TOO_LARGE = "too_large"
STATUS_NOMINATIVE = "nominative"
# 2.5.4 : 42501 SANS code PRES_* (EXECUTE retiré, publication suspendue côté base)
STATUS_PRIVILEGE = "privilege"

HINT_NAME_EXISTS = "PRES_NAME_EXISTS"
HINT_VERSION_CONFLICT = "PRES_VERSION_CONFLICT"
HINT_BAD_PATH = "PRES_BAD_PATH"
HINT_BAD_CONTENT = "PRES_BAD_CONTENT"
HINT_BAD_NAME = "PRES_BAD_NAME"
HINT_BAD_KIND = "PRES_BAD_KIND"
HINT_KIND_FIXED = "PRES_KIND_FIXED"
HINT_NOT_ATTACHED = "PRES_NOT_ATTACHED"
HINT_TOO_MANY_FILES = "PRES_TOO_MANY_FILES"
HINT_COLL_NOT_FOUND = "PRES_COLL_NOT_FOUND"
HINT_NOT_FOUND = "PRES_NOT_FOUND"
HINT_COLL_NOT_OWNER = "PRES_COLL_NOT_OWNER"
HINT_NOT_OWNER = "PRES_NOT_OWNER"
HINT_PROJET_FIXED = "PRES_PROJET_FIXED"

HINT_STATUS = {
    HINT_VERSION_CONFLICT: STATUS_CONFLICT,
    HINT_NAME_EXISTS: STATUS_NAME_TAKEN,
    HINT_COLL_NOT_FOUND: STATUS_GONE,
    HINT_NOT_FOUND: STATUS_GONE,
    HINT_COLL_NOT_OWNER: STATUS_DENIED,
    HINT_NOT_OWNER: STATUS_DENIED,
    "QGISP_NOT_OWNER": STATUS_DENIED,
    "QGISP_ADMIN_ONLY": STATUS_DENIED,
    "PRES_NOT_CONTRIBUTOR": STATUS_NOT_CONTRIBUTOR,
    "PRES_PROJET_FORBIDDEN": STATUS_PROJET_DENIED,
    "QGISP_PROJET_FORBIDDEN": STATUS_PROJET_DENIED,
    "PRES_QGIS_FORBIDDEN": STATUS_QGIS_DENIED,
    "PRES_NOT_ELIGIBLE": STATUS_INELIGIBLE,
    "PRES_SUCCESSOR_NOT_ELIGIBLE": STATUS_SUCCESSOR_INELIGIBLE,
    HINT_BAD_NAME: STATUS_INVALID,
    "PRES_BAD_ARGS": STATUS_INVALID,
    HINT_NOT_ATTACHED: STATUS_INVALID,
    HINT_BAD_KIND: STATUS_INVALID,
    HINT_BAD_CONTENT: STATUS_INVALID,
    HINT_BAD_PATH: STATUS_INVALID,
    HINT_KIND_FIXED: STATUS_INVALID,
    HINT_PROJET_FIXED: STATUS_INVALID,
    "PRES_TOO_LARGE": STATUS_TOO_LARGE,
    HINT_TOO_MANY_FILES: STATUS_TOO_LARGE,
    "QGISP_NOT_NOMINATIVE": STATUS_NOMINATIVE,
    # Migration, socle, rollback : jamais attendus d'un poste ; erreur générique.
    "PRES_SHARE_DATA": STATUS_ERROR,
    "PRES_COLL_UNTRACKED": STATUS_ERROR,
    "PRES_UNTRACKED": STATUS_ERROR,
    "PRES_ROLLBACK_HAS_DATA": STATUS_ERROR,
}
