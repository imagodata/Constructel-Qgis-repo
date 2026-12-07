"""Bridge 2.5 : filtre OSIRIS sur l'emprise des operateurs du projet
(spec docs/superpowers/specs/2026-12-07-bridge-filtre-osiris-emprise-design.md).

Logique pure : ni qgis, ni Qt, ni psycopg2. Les couches sont lues par
duck-typing (``providerType``, ``source``, ``fields``, ``subsetString``,
``setSubsetString``, ``isEditable``, proprietes personnalisees), comme les
couches QGIS reelles. Le controleur (bridge_osiris_filter_controller) relie
cette logique au projet, au menu et aux messages.

Contrat avec la base Farois (fixe le 07/12/2026, pose par un autre lot) :
  * colonne ``operator_codes text[]`` sur les sept tables OSIRIS du catalogue ;
  * vue ``osiris.v_operator_footprint_status`` (operator_code, schema_name,
    has_footprint, buffer_m, computed_at), une ligne par operateur actif ;
  * filtre ``"operator_codes" && ARRAY['WYRE']::text[]``.
Base sans la vue ni la colonne : rien n'est touche (comportement 2.4.1).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Sequence

from .bridge_nominatif import datasource_param
from .bridge_operators import is_safe_schema

OSIRIS_SCHEMA = "osiris"
# Les sept tables OSIRIS du catalogue (decision 3 du 07/12) ; copie litterale
# de bridge_project_init.LAYER_CATALOG, gardee par test_bridge25_osiris_filter.
OSIRIS_FILTER_TABLES = frozenset({
    "frozen_zones", "worksites", "chantiers_autorises", "phases_in_progress",
    "hypercoordination_zones", "deviations", "events",
})
OPERATOR_CODES_COLUMN = "operator_codes"
FOOTPRINT_VIEW = "osiris.v_operator_footprint_status"

# Etat du projet : "1" = active ; absent ou autre valeur = desactive
# (decision 1 : desactive a la creation d'un projet).
PROJECT_SCOPE = "bridge"
PROJECT_KEY = "osiris_footprint_filter"
# Marque de couche : texte exact du filtre pose par le Bridge. Un filtre
# different est celui de la personne : jamais modifie, jamais vide.
LAYER_MARK_PROPERTY = "constructel_bridge/osiris_filter"

# Vue presente ET lisible : une seule requete sur le catalogue, sans erreur
# serveur quand la vue manque (to_regclass -> NULL -> false).
FOOTPRINT_DETECT_QUERY = (
    "SELECT COALESCE(pg_catalog.has_table_privilege("
    "pg_catalog.to_regclass('osiris.v_operator_footprint_status'), 'SELECT'), false)"
)
FOOTPRINT_QUERY = (
    "SELECT operator_code::text, schema_name::text, has_footprint, buffer_m, computed_at "
    "FROM osiris.v_operator_footprint_status"
)

# Code d'operateur (ref.operateurs.code) admis dans le filtre : identifiant
# simple, il est ecrit entre apostrophes dans le SQL de la couche.
_CODE_RE = re.compile(r"^[A-Za-z0-9_]{1,63}$")


@dataclass(frozen=True)
class FootprintStatus:
    operator_code: str
    schema_name: str
    has_footprint: bool
    buffer_m: Optional[float] = None
    computed_at: Optional[str] = None


def parse_footprint_rows(rows: Iterable[Sequence]) -> dict[str, FootprintStatus]:
    """Lignes de FOOTPRINT_QUERY -> {schema: statut}. Une ligne au code ou au
    schema douteux est ignoree ; premiere ligne gardee pour un schema."""
    statuses: dict[str, FootprintStatus] = {}
    for row in rows or ():
        try:
            code, schema, has_footprint = row[0], row[1], row[2]
        except (TypeError, IndexError):
            continue
        buffer_m = row[3] if len(row) > 3 else None
        computed_at = row[4] if len(row) > 4 else None
        if not isinstance(code, str) or not _CODE_RE.fullmatch(code) or not is_safe_schema(schema):
            continue
        if schema in statuses:
            continue
        try:
            buffer_value = float(buffer_m) if buffer_m is not None else None
        except (TypeError, ValueError):
            buffer_value = None
        statuses[schema] = FootprintStatus(
            operator_code=code,
            schema_name=schema,
            has_footprint=has_footprint is True,
            buffer_m=buffer_value,
            computed_at=str(computed_at) if computed_at is not None else None,
        )
    return statuses


def filter_expression(codes: Sequence[str]) -> str:
    """``"operator_codes" && ARRAY['WYRE','ORANGE']::text[]`` (ordre recu,
    doublons retires). Leve ValueError sur un code non admis ou une liste vide."""
    unique = list(dict.fromkeys(codes))
    if not unique:
        raise ValueError("aucun code operateur")
    for code in unique:
        if not isinstance(code, str) or not _CODE_RE.fullmatch(code):
            raise ValueError(f"code operateur invalide : {code!r}")
    literals = ",".join(f"'{code}'" for code in unique)
    return f'"{OPERATOR_CODES_COLUMN}" && ARRAY[{literals}]::text[]'


# --- Plan : quels operateurs filtrent, lesquels n'ont pas d'emprise ---------------

PLAN_UNAVAILABLE = "unavailable"   # vue absente / illisible / hors connexion : bascule masquee
PLAN_NO_OPERATOR = "no_operator"   # projet sans operateur : grisee
PLAN_NO_FOOTPRINT = "no_footprint"  # aucun operateur du projet n'a d'emprise : grisee
PLAN_READY = "ready"               # au moins un operateur a une emprise : active


@dataclass(frozen=True)
class FilterPlan:
    state: str
    codes: tuple = ()          # codes filtres (operateurs avec emprise, ordre du projet)
    with_footprint: tuple = ()     # libelles des operateurs filtres
    without_footprint: tuple = ()  # libelles des operateurs sans emprise (ou absents de la vue)

    @property
    def expression(self) -> Optional[str]:
        return filter_expression(self.codes) if self.state == PLAN_READY else None


def plan_for(project_schemas: Sequence[str], statuses: Optional[Mapping[str, FootprintStatus]],
             labels: Optional[Mapping[str, str]] = None) -> FilterPlan:
    """Plan du filtre pour les operateurs du projet (*project_schemas*,
    ``bridge/operator`` dans l'ordre). *statuses* None : vue indisponible.
    Un operateur du projet absent de la vue compte comme sans emprise."""
    if statuses is None:
        return FilterPlan(PLAN_UNAVAILABLE)
    labels = labels or {}
    schemas = list(dict.fromkeys(s for s in project_schemas if s))
    if not schemas:
        return FilterPlan(PLAN_NO_OPERATOR)
    codes, with_fp, without_fp = [], [], []
    for schema in schemas:
        label = labels.get(schema) or schema
        status = statuses.get(schema)
        if status is not None and status.has_footprint:
            if status.operator_code not in codes:
                codes.append(status.operator_code)
            with_fp.append(label)
        else:
            without_fp.append(label)
    if not codes:
        return FilterPlan(PLAN_NO_FOOTPRINT, (), (), tuple(without_fp))
    return FilterPlan(PLAN_READY, tuple(codes), tuple(with_fp), tuple(without_fp))


def parse_enabled(raw) -> bool:
    """``bridge/osiris_footprint_filter`` -> active : "1" / "true" seulement."""
    return str(raw if raw is not None else "").strip().lower() in ("1", "true")


# --- Couches ------------------------------------------------------------------------

def osiris_table_of(layer) -> Optional[str]:
    """Table OSIRIS du catalogue lue par *layer* (fournisseur postgres,
    source ``osiris.<table>`` d'une des sept), sinon None. Le repli
    ``v_frozen_zones_communs`` n'en fait pas partie."""
    try:
        if layer.providerType() != "postgres":
            return None
        table = datasource_param(layer.source() or "", "table") or ""
    except Exception:  # noqa: BLE001 -- couche detruite ou exotique
        return None
    schema, sep, name = table.partition(".")
    if sep and schema == OSIRIS_SCHEMA and name in OSIRIS_FILTER_TABLES:
        return name
    return None


def has_operator_codes(layer) -> bool:
    """La couche porte reellement la colonne ``operator_codes`` (champs du
    fournisseur, aucune requete). Couche invalide : False."""
    try:
        if hasattr(layer, "isValid") and not layer.isValid():
            return False
        return layer.fields().indexOf(OPERATOR_CODES_COLUMN) >= 0
    except Exception:  # noqa: BLE001
        return False


def is_osiris_filter_layer(layer) -> bool:
    return osiris_table_of(layer) is not None


def _mark_of(layer) -> str:
    try:
        value = layer.customProperty(LAYER_MARK_PROPERTY, "")
    except Exception:  # noqa: BLE001
        return ""
    return value if isinstance(value, str) else ""


def _is_editing(layer) -> bool:
    try:
        return bool(layer.isEditable())
    except Exception:  # noqa: BLE001
        return False


# Issues par couche
APPLIED = "applied"          # filtre pose (ou mis a jour)
ALREADY = "already"          # deja pose a l'identique
REMOVED = "removed"          # filtre du Bridge retire
USER_FILTER = "user_filter"  # filtre de la personne : laisse tel quel
EDITING = "editing"          # couche en edition : filtre non change
NO_COLUMN = "no_column"      # pas de colonne operator_codes : laissee entiere
REFUSED = "refused"          # setSubsetString a rendu False
UNTOUCHED = "untouched"      # rien a faire (retrait sans filtre du Bridge)


def apply_to_layer(layer, wanted: Optional[str]) -> str:
    """Pose (*wanted* : expression) ou retire (*wanted* None) le filtre du
    Bridge sur une couche OSIRIS. Ne modifie jamais un filtre qui n'est pas
    celui de la marque ; ne leve jamais pour une couche refusee."""
    mark = _mark_of(layer)
    current = layer.subsetString() or ""
    if mark and current != mark:
        # Filtre retouche ou vide a la main : il n'est plus celui du Bridge.
        layer.removeCustomProperty(LAYER_MARK_PROPERTY)
        mark = ""
    if wanted is None:
        if not mark:
            return UNTOUCHED
        if _is_editing(layer):
            return EDITING
        if not layer.setSubsetString(""):
            return REFUSED
        layer.removeCustomProperty(LAYER_MARK_PROPERTY)
        return REMOVED
    if not has_operator_codes(layer):
        return NO_COLUMN
    if mark and current == wanted:
        return ALREADY
    if current and not mark:
        return USER_FILTER
    if _is_editing(layer):
        return EDITING
    if not layer.setSubsetString(wanted):
        return REFUSED
    layer.setCustomProperty(LAYER_MARK_PROPERTY, wanted)
    return APPLIED


@dataclass
class ApplyReport:
    """Issues d'un passage sur les couches : noms par issue."""
    by_outcome: dict

    def names(self, outcome: str) -> list:
        return list(self.by_outcome.get(outcome, ()))

    def count(self, *outcomes: str) -> int:
        return sum(len(self.by_outcome.get(o, ())) for o in outcomes)


def apply_to_layers(layers: Iterable, wanted: Optional[str]) -> ApplyReport:
    """apply_to_layer sur chaque couche OSIRIS de *layers* ; une couche qui
    leve est comptee REFUSED, jamais propagee."""
    by_outcome: dict = {}
    for layer in layers:
        if not is_osiris_filter_layer(layer):
            continue
        try:
            outcome = apply_to_layer(layer, wanted)
        except Exception:  # noqa: BLE001 -- couche detruite entre-temps
            outcome = REFUSED
        try:
            name = layer.name()
        except Exception:  # noqa: BLE001
            name = "?"
        by_outcome.setdefault(outcome, []).append(name)
    return ApplyReport(by_outcome)
