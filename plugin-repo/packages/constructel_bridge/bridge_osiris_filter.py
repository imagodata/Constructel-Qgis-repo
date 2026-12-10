"""Bridge 2.5 : filtre OSIRIS sur l'emprise des operateurs du projet
(spec docs/superpowers/specs/2026-12-07-bridge-filtre-osiris-emprise-design.md).

Logique pure : ni qgis, ni Qt, ni psycopg2. Les couches sont lues par
duck-typing (``providerType``, ``source``, ``fields``, ``subsetString``,
``setSubsetString``, ``isEditable``, ``isValid``, proprietes personnalisees),
comme les couches QGIS reelles. Le controleur (bridge_osiris_filter_controller)
relie cette logique au projet, au menu et aux messages.

Contrat avec la base Farois (fixe le 07/12/2026, pose par un autre lot) :
  * colonne ``operator_codes text[]`` sur les sept tables OSIRIS du catalogue ;
  * vue ``osiris.v_operator_footprint_status`` (operator_code, schema_name,
    has_footprint, buffer_m, computed_at), une ligne par operateur actif ;
  * filtre ``"operator_codes" && ARRAY['WYRE']::text[]``.
Base sans la vue ni la colonne : rien n'est pose (comportement 2.4.1) ; un
filtre du Bridge deja present y est retire (reparation, revue du 07/12).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Iterable, Mapping, Optional, Sequence

from .bridge_nominatif import datasource_param, parse_datasource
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
# Marque de couche : texte du filtre pose par le Bridge. Un filtre different
# est celui de la personne : jamais modifie, jamais vide.
LAYER_MARK_PROPERTY = "constructel_bridge/osiris_filter"
# Exclusion de couche : filtre du Bridge vide a la main. Respectee par les
# passages implicites ; effacee par une activation explicite.
LAYER_EXCLUDED_PROPERTY = "constructel_bridge/osiris_filter_excluded"

# Requetes sur le seul catalogue PostgreSQL : jamais d'erreur faute de droits
# (to_regclass leve « permission denied for schema » sans USAGE, revue F8).
FOOTPRINT_DETECT_QUERY = (
    "SELECT COALESCE(bool_or(pg_catalog.has_schema_privilege(n.oid, 'USAGE') "
    "AND pg_catalog.has_table_privilege(c.oid, 'SELECT')), false) "
    "FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'osiris' AND c.relname = 'v_operator_footprint_status'"
)
# Tables OSIRIS du catalogue qui portent la colonne operator_codes dans la
# base connectee (pg_attribute : lisible par tous, droits ou non).
COLUMN_TABLES_QUERY = (
    "SELECT c.relname::text FROM pg_catalog.pg_attribute a "
    "JOIN pg_catalog.pg_class c ON c.oid = a.attrelid "
    "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'osiris' AND a.attname = 'operator_codes' AND a.attnum > 0 "
    "AND NOT a.attisdropped AND c.relname = ANY(%s::text[])"
)
FOOTPRINT_QUERY = (
    "SELECT operator_code::text, schema_name::text, has_footprint, buffer_m, computed_at "
    "FROM osiris.v_operator_footprint_status ORDER BY operator_code, schema_name"
)

# Code d'operateur (ref.operateurs.code) admis dans le filtre : identifiant
# simple, il est ecrit entre apostrophes dans le SQL de la couche.
_CODE_RE = re.compile(r"^[A-Za-z0-9_]{1,63}$")
_ARRAY_RE = re.compile(r"ARRAY\[([^\]]*)\]")


def column_tables_params() -> tuple:
    return (sorted(OSIRIS_FILTER_TABLES),)


def parse_column_tables(rows) -> frozenset:
    return frozenset(r[0] for r in rows or () if r and r[0] in OSIRIS_FILTER_TABLES)


@dataclass(frozen=True)
class FootprintStatus:
    operator_code: str
    schema_name: str
    has_footprint: bool
    buffer_m: Optional[float] = None
    computed_at: Optional[str] = None


@dataclass(frozen=True)
class BaseInfo:
    """Ce que la base connectee dit du contrat : *statuses* None si la vue est
    absente ou illisible ; *column_tables* : tables OSIRIS qui portent la
    colonne (lu sur le catalogue, toujours connu une fois connecte)."""
    statuses: Optional[Mapping[str, FootprintStatus]]
    column_tables: frozenset = frozenset()


def parse_footprint_rows(rows: Iterable[Sequence], log: Optional[Callable[[str], None]] = None
                         ) -> dict[str, FootprintStatus]:
    """Lignes de FOOTPRINT_QUERY -> {schema: statut}. Une ligne au code ou au
    schema douteux est ignoree et journalisee ; premiere ligne gardee pour un
    schema."""
    statuses: dict[str, FootprintStatus] = {}
    for row in rows or ():
        try:
            code, schema, has_footprint = row[0], row[1], row[2]
        except (TypeError, IndexError):
            continue
        buffer_m = row[3] if len(row) > 3 else None
        computed_at = row[4] if len(row) > 4 else None
        if not isinstance(code, str) or not _CODE_RE.fullmatch(code) or not is_safe_schema(schema):
            if log is not None:
                log(f"Emprise OSIRIS ignoree : code {code!r} / schema {schema!r} hors format")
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


def canonical(text) -> str:
    """Forme comparee d'un filtre : blancs normalises (le texte relu apres
    un enregistrement de projet peut differer par ses espaces)."""
    return " ".join(str(text or "").split())


def codes_of(expression) -> Optional[frozenset]:
    """Codes d'un filtre du Bridge (``ARRAY['A','B']``), None si illisible."""
    match = _ARRAY_RE.search(str(expression or ""))
    if not match:
        return None
    codes = [part.strip().strip("'") for part in match.group(1).split(",")]
    return frozenset(c for c in codes if c) or None


# --- Plan : quels operateurs filtrent, lesquels n'ont pas d'emprise ---------------

PLAN_UNAVAILABLE = "unavailable"   # vue absente / illisible / hors connexion
PLAN_NO_OPERATOR = "no_operator"   # projet sans operateur
PLAN_NO_FOOTPRINT = "no_footprint"  # aucun operateur du projet n'a d'emprise
PLAN_READY = "ready"               # au moins un operateur a une emprise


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
    source ``osiris.<table>`` d'une des sept), sinon None. Les vues de
    repli des logins communs (``v_*_communs``, CATALOG_FALLBACKS) n'en font
    pas partie : elles n'ont pas ``operator_codes``."""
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


def is_osiris_filter_layer(layer) -> bool:
    return osiris_table_of(layer) is not None


def _valid(layer) -> bool:
    try:
        return bool(layer.isValid()) if hasattr(layer, "isValid") else True
    except Exception:  # noqa: BLE001
        return False


def has_operator_codes(layer) -> bool:
    """La couche porte la colonne ``operator_codes`` selon ses champs (repli
    quand le catalogue de la base n'est pas connu). Couche invalide : False."""
    try:
        if not _valid(layer):
            return False
        return layer.fields().indexOf(OPERATOR_CODES_COLUMN) >= 0
    except Exception:  # noqa: BLE001
        return False


def source_sql(source: str) -> str:
    """Filtre ``sql=`` d'une datasource postgres (vide s'il n'y en a pas)."""
    text = source or ""
    position = parse_datasource(text)[1]
    if position is None:
        return ""
    return text[position:].split("=", 1)[1].strip()


def source_without_sql(source: str) -> str:
    """Datasource sans son ``sql=`` final, tout le reste a l'octet pres."""
    text = source or ""
    position = parse_datasource(text)[1]
    return text if position is None else text[:position].rstrip()


def current_filter(layer) -> str:
    """Filtre courant : ``subsetString`` d'une couche valide ; pour une
    couche invalide (QGIS n'a pas de fournisseur fiable), le ``sql=`` de sa
    source, celui que QGIS ecrira dans le projet."""
    if _valid(layer):
        return layer.subsetString() or ""
    return source_sql(layer.source())


def _prop(layer, key) -> str:
    try:
        value = layer.customProperty(key, "")
    except Exception:  # noqa: BLE001
        return ""
    return value if isinstance(value, str) else ("" if value is None else str(value))


def has_bridge_filter(layer) -> bool:
    """Le filtre courant est celui que le Bridge a pose (marque egale, a
    blancs pres). Lecture seule."""
    try:
        mark = canonical(_prop(layer, LAYER_MARK_PROPERTY))
        return bool(mark) and canonical(current_filter(layer)) == mark
    except Exception:  # noqa: BLE001
        return False


def is_excluded(layer) -> bool:
    return _prop(layer, LAYER_EXCLUDED_PROPERTY) == "1"


def _is_editing(layer) -> bool:
    try:
        return bool(layer.isEditable())
    except Exception:  # noqa: BLE001
        return False


# Issues par couche
APPLIED = "applied"          # filtre pose (ou elargi)
ALREADY = "already"          # deja pose a l'identique
REMOVED = "removed"          # filtre du Bridge retire (clic)
REPAIRED = "repaired"        # filtre du Bridge retire : la base n'a pas la colonne
USER_FILTER = "user_filter"  # filtre de la personne : laisse tel quel
EDITING = "editing"          # couche en edition : filtre non change (ajuste a la fin)
NO_COLUMN = "no_column"      # pas de colonne operator_codes : laissee entiere
REFUSED = "refused"          # QGIS a refuse le changement
UNTOUCHED = "untouched"      # rien a faire
EXCLUDED = "excluded"        # filtre vide a la main : respecte en implicite
KEPT = "kept"                # filtre du Bridge garde (perte d'emprise en implicite)
INVALID = "invalid"          # couche invalide : aucun filtre pose


@dataclass(frozen=True)
class LayerContext:
    """*wanted* : filtre voulu (None : aucun) ; *explicit* : clic de la
    personne ; *column* : la table porte la colonne dans la base connectee
    (None : inconnu, repli sur les champs) ; *repair* : la base connectee est
    celle de la couche et son catalogue est lu (reparation permise) ;
    *remove_source_sql* : retire le ``sql=`` d'une couche invalide."""
    wanted: Optional[str]
    explicit: bool
    column: Optional[bool] = None
    repair: bool = False
    remove_source_sql: Optional[Callable] = None


def _classify(layer) -> bool:
    """True si le filtre courant est celui du Bridge. Marque perimee : filtre
    vide a la main -> exclusion memorisee ; filtre retouche -> il devient
    celui de la personne. La marque est retiree dans les deux cas."""
    mark = canonical(_prop(layer, LAYER_MARK_PROPERTY))
    if not mark:
        return False
    current = canonical(current_filter(layer))
    if current == mark:
        return True
    layer.removeCustomProperty(LAYER_MARK_PROPERTY)
    if not current:
        layer.setCustomProperty(LAYER_EXCLUDED_PROPERTY, "1")
    return False


def _remove(layer, ctx: LayerContext, done: str) -> str:
    if _is_editing(layer):
        return EDITING
    if _valid(layer):
        ok = layer.setSubsetString("")
    elif ctx.remove_source_sql is not None:
        ok = ctx.remove_source_sql(layer)
    else:
        ok = False
    if not ok:
        return REFUSED
    layer.removeCustomProperty(LAYER_MARK_PROPERTY)
    return done


def settle_layer(layer, ctx: LayerContext) -> str:
    """Aligne une couche OSIRIS sur *ctx* (regles A a E de la spec) :

    * reparation, tout passage : filtre du Bridge sur une table sans la
      colonne dans la base connectee -> retire ;
    * passage implicite : ne retire jamais un filtre pour une raison
      d'emprise, respecte une exclusion, n'elargit qu'un filtre du Bridge ;
    * clic : pose partout (exclusions effacees) ou retire partout ;
    * un filtre de la personne n'est jamais touche."""
    bridge = _classify(layer)
    if bridge and ctx.repair and ctx.column is False:
        return _remove(layer, ctx, REPAIRED)
    if ctx.wanted is None:
        if ctx.explicit:
            layer.removeCustomProperty(LAYER_EXCLUDED_PROPERTY)
            if bridge:
                return _remove(layer, ctx, REMOVED)
        return UNTOUCHED
    if ctx.explicit:
        layer.removeCustomProperty(LAYER_EXCLUDED_PROPERTY)
    elif is_excluded(layer):
        return EXCLUDED
    if not _valid(layer):
        return INVALID
    column = ctx.column if ctx.column is not None else has_operator_codes(layer)
    if not column:
        return NO_COLUMN
    current = canonical(current_filter(layer))
    if bridge and current == canonical(ctx.wanted):
        return ALREADY
    if current and not bridge:
        return USER_FILTER
    if bridge and not ctx.explicit:
        new, old = codes_of(ctx.wanted), codes_of(current)
        if new is None or old is None or not new >= old:
            return KEPT   # perte d'emprise : rien n'est retire sans clic (regle B)
    if _is_editing(layer):
        return EDITING
    if not layer.setSubsetString(ctx.wanted):
        return REFUSED
    layer.setCustomProperty(LAYER_MARK_PROPERTY, ctx.wanted)
    return APPLIED


def apply_to_layer(layer, wanted: Optional[str], *, explicit: bool = True, column: Optional[bool] = None,
                   repair: bool = False, remove_source_sql: Optional[Callable] = None) -> str:
    """Raccourci de settle_layer (clic par defaut)."""
    return settle_layer(layer, LayerContext(wanted, explicit, column, repair, remove_source_sql))


@dataclass
class ApplyReport:
    """Issues d'un passage sur les couches : noms par issue, couches
    sautees parce qu'en edition (a reprendre a la fin de l'edition) et
    filtres gardes (KEPT) avec leurs codes : ``(nom, codes poses, codes
    voulus)``, chaque jeu trie ou None s'il est illisible."""
    by_outcome: dict
    editing_layers: list = field(default_factory=list)
    kept: list = field(default_factory=list)

    def names(self, outcome: str) -> list:
        return list(self.by_outcome.get(outcome, ()))

    def count(self, *outcomes: str) -> int:
        return sum(len(self.by_outcome.get(o, ())) for o in outcomes)


def apply_to_layers(layers: Iterable, context_for: Callable[[object], LayerContext]) -> ApplyReport:
    """settle_layer sur chaque couche OSIRIS de *layers*, contexte par couche ;
    une couche qui leve est comptee REFUSED, jamais propagee."""
    by_outcome: dict = {}
    editing = []
    kept = []
    for layer in layers:
        if not is_osiris_filter_layer(layer):
            continue
        ctx = None
        try:
            ctx = context_for(layer)
            outcome = settle_layer(layer, ctx)
        except Exception:  # noqa: BLE001 -- couche detruite entre-temps
            outcome = REFUSED
        try:
            name = layer.name()
        except Exception:  # noqa: BLE001
            name = "?"
        by_outcome.setdefault(outcome, []).append(name)
        if outcome == EDITING:
            editing.append(layer)
        elif outcome == KEPT:
            try:
                kept.append((name, _sorted_codes(current_filter(layer)), _sorted_codes(ctx.wanted)))
            except Exception:  # noqa: BLE001 -- journal seulement
                kept.append((name, None, None))
    return ApplyReport(by_outcome, editing, kept)


def _sorted_codes(expression) -> Optional[tuple]:
    codes = codes_of(expression)
    return tuple(sorted(codes)) if codes is not None else None
