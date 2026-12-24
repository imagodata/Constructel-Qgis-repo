# -*- coding: utf-8 -*-
"""
Constructel Bridge 2.5.7 (completee en 2.5.8 a 2.5.10) — libelles de la legende (regles et categories du
rendu) en FR / EN / PT.

Structure : ``LEGEND_LABELS[table] = (entree, ...)``, une entree par regle
(rendu par regles) ou par categorie (rendu categorise) : ``{"fr", "en",
"pt", "aliases"}``. ``table`` est le nom de la table PostgreSQL de la
source, quel que soit le schema (wyre, orange, proximus...).

Une regle est reconnue par son LIBELLE, jamais par son filtre : le libelle
courant est cherche parmi les trois traductions et les ``aliases`` de
l'entree (libelle d'origine du style quand il n'est pas repris tel quel,
libelles du QML embarque de repli). Un libelle inconnu (style modifie,
libelle saisi a la main) n'est pas touche ; un libelle saisi a la main qui
reprend un texte de la table est traduit comme lui. Les expressions de
filtre, les valeurs des categories et les symboles ne changent jamais.

Reversibilite : le premier passage met un libelle d'origine (alias) sous sa
forme de la table ; ensuite FR -> PT -> FR redonne exactement le meme texte.

Sources des libelles :
  * ``public.layer_styles`` (stylename ``default``), identiques aux
    ``styles/*.qml`` de Farois ``main`` apres la migration 685 ;
  * ``styles/*.qml`` embarques dans le plugin (repli sans style en base).

Vocabulaire des statuts aligne sur ``ref.statuses`` (label_fr / label_en /
label_pt). Le francais garde le libelle du style quand il est deja en
francais ; les emojis des styles en base sont conserves dans les trois
langues (ceux du QML embarque des conduites, repli seulement, sont
remplaces par les libelles du style en base).
"""

from __future__ import annotations


def _l(fr: str, en: str, pt: str, *aliases: str) -> dict:
    return {"fr": fr, "en": en, "pt": pt, "aliases": tuple(aliases)}


# Statuts des zones (meme libelle d'origine, meme traduction, pour les quatre
# couches de zones).
_PLANNED = _l("📋 Planifié", "📋 Planned", "📋 Planeado")
_STARTED = _l("🔧 Démarré", "🔧 Started", "🔧 Iniciado")
_CONSTRUCTED = _l("✅ Construit", "✅ Constructed", "✅ Construído")
_PARTIALLY_DELIVERED = _l("📦 Partiellement livré", "📦 Partially delivered", "📦 Parcialmente entregue",
                          "📦 Partially Delivered")
# Categorie de repli (valeur vide) des zones POP et drop.
_OTHER_ZONE = _l("Autre statut ou sans statut", "Other status or none", "Outro estado ou sem estado")


def _poc_statuses(prefix: str, *, as_built: bool) -> tuple:
    """Statuts d'un POC (facade « FP » ou souterrain « POC ») : libelle
    « <prefixe> — <statut> » des regles filles de structures."""
    entries = [
        _l(f"{prefix} — À faire", f"{prefix} — To do", f"{prefix} — A fazer", f"{prefix} — TODO"),
        _l(f"{prefix} — Construction planifiée", f"{prefix} — Construction planned",
           f"{prefix} — Construção planeada", f"{prefix} — CP"),
        _l(f"{prefix} — Construit", f"{prefix} — Constructed", f"{prefix} — Construído"),
        _l(f"{prefix} — Épissurage planifié", f"{prefix} — Splice planned", f"{prefix} — Emenda planeada",
           f"{prefix} — SP"),
        _l(f"{prefix} — Épissé", f"{prefix} — Spliced", f"{prefix} — Emendado"),
        _l(f"{prefix} — Mesure planifiée", f"{prefix} — Measurement planned", f"{prefix} — Medição planeada",
           f"{prefix} — MP"),
        _l(f"{prefix} — Mesuré", f"{prefix} — Measured", f"{prefix} — Medido"),
    ]
    if as_built:
        entries.append(_l(f"{prefix} — As-built", f"{prefix} — As-built", f"{prefix} — As-built",
                          f"{prefix} — As-Built"))
    return tuple(entries)


def _splice_statuses(prefix: str) -> tuple:
    """Statuts d'epissurage d'une armoire (« CAB ») ou d'une chambre (« MH »)."""
    return (
        _l(f"{prefix} — À faire", f"{prefix} — To do", f"{prefix} — A fazer", f"{prefix} — TODO"),
        _l(f"{prefix} — Partiellement épissé", f"{prefix} — Partially spliced",
           f"{prefix} — Parcialmente emendado", f"{prefix} — Partially Spliced"),
        _l(f"{prefix} — Épissé", f"{prefix} — Spliced", f"{prefix} — Emendado"),
    )


LEGEND_LABELS: dict[str, tuple[dict, ...]] = {
    # -- Infrastructure (par operateur) ------------------------------------------
    "cables": (
        _l("Façade / aérien – À faire", "Facade / aerial – To do", "Fachada / aéreo – A fazer"),
        _l("Façade / aérien – Pose planifiée", "Facade / aerial – Installation planned",
           "Fachada / aéreo – Instalação planeada"),
        _l("Façade / aérien – Posé", "Facade / aerial – Installed", "Fachada / aéreo – Instalado"),
        _l("Façade / aérien – As-built", "Facade / aerial – As-built", "Fachada / aéreo – As-built"),
        _l("Souterrain – À faire", "Underground – To do", "Subterrâneo – A fazer"),
        _l("Souterrain – Pose planifiée", "Underground – Installation planned",
           "Subterrâneo – Instalação planeada"),
        _l("Souterrain – Posé", "Underground – Installed", "Subterrâneo – Instalado"),
        _l("Souterrain – Soufflage planifié", "Underground – Blowing planned",
           "Subterrâneo – Sopragem planeada"),
        _l("Souterrain – Soufflé", "Underground – Blown", "Subterrâneo – Soprado"),
        _l("Souterrain – As-built", "Underground – As-built", "Subterrâneo – As-built"),
    ),
    "ducts": (
        # Regles parentes du style Farois 691 : reseau (toutes echelles du style)
        # et fourreaux de drop (visibles jusqu'au 1:1 000). Les regles filles
        # reprennent les quatre statuts ci-dessous.
        _l("Réseau", "Network", "Rede"),
        _l("Drops (jusqu'au 1:1 000)", "Drops (up to 1:1,000)", "Drops (até 1:1 000)"),
        _l("À faire", "To do", "A fazer", "⚪ TODO"),
        _l("Construction planifiée", "Construction planned", "Construção planeada"),
        _l("Construit", "Constructed", "Construído", "🔵 Constructed (pose)"),
        _l("As-built", "As-built", "As-built", "✅ As-Built"),
        # QML embarque (repli) : deux regles CP selon l'echelle.
        _l("CP : 0 - 5000 (planifié)", "CP: 0 - 5000 (planned)", "CP: 0 - 5000 (planeado)",
           "CP : 0 - 5000 (planifie)"),
        _l("CP : 5000 - 0 (planifié)", "CP: 5000 - 0 (planned)", "CP: 5000 - 0 (planeado)",
           "CP : 5000 - 0 (planifie)"),
    ),
    "subducts": (
        _l("⚪ À faire", "⚪ To do", "⚪ A fazer", "⚪ TODO"),
        _l("🟡 BP (soufflage planifié)", "🟡 BP (blowing planned)", "🟡 BP (sopragem planeada)",
           "🟡 BP (soufflage planifie)"),
        _l("💨 Soufflé", "💨 Blown", "💨 Soprado", "💨 Blown (souffle)"),
        _l("✅ As-built", "✅ As-built", "✅ As-built", "✅ As-Built"),
        _l("❓ Autre", "❓ Other", "❓ Outro"),
    ),
    "structures": (
        _l("Armoire", "Cabinet", "Armário"),
        *_splice_statuses("CAB"),
        _l("PDP / DP / Chambre", "PDP / DP / Manhole", "PDP / DP / Caixa de visita"),
        *_splice_statuses("MH"),
        _l("POC façade", "POC facade", "POC fachada"),
        *_poc_statuses("FP", as_built=False),
        _l("POC souterrain", "POC underground", "POC subterrâneo"),
        *_poc_statuses("POC", as_built=True),
        _l("Point d'accès", "Access point", "Ponto de acesso", "Access Point"),
        _l("Point de jonction", "Junction point", "Ponto de junção", "Junction Point"),
        _l("Point de raccordement drop", "Drop connection point", "Ponto de ligação drop",
           "Drop Connection Point"),
    ),
    "demand_points": (
        # Gloses reprises du style (LE = Loose End, PD = Partial Delivery),
        # qui different de ref.statuses (LE = Exclusion legale, PD = En attente).
        _l("N-HP - Non Home Passed", "N-HP - Not Home Passed", "N-HP - Non Home Passed"),
        _l("LE - Extrémité libre", "LE - Loose End", "LE - Ponta solta"),
        _l("PD - Livraison partielle", "PD - Partial Delivery", "PD - Entrega parcial"),
        _l("HP - Home Passed", "HP - Home Passed", "HP - Home Passed"),
    ),
    "trench_segments": (
        # Regles parentes du style Farois 692 : hors drop et drop (visibles
        # jusqu'au 1:1 000) ; les regles filles reprennent les statuts.
        _l("Segments (hors drop)", "Segments (excluding drop)", "Segmentos (exceto drop)"),
        _l("Segments drop (jusqu'au 1:1 000)", "Drop segments (up to 1:1,000)", "Segmentos drop (até 1:1 000)"),
        _l("À revoir (review_reason)", "To review (review_reason)", "A rever (review_reason)",
           "A revoir (review_reason)"),
        _l("TODO - à faire", "TODO - to do", "TODO - a fazer", "TODO - a faire"),
        _l("CP - planifié", "CP - planned", "CP - planeado", "CP - planifie"),
        _l("CONSTRUCTED - construit", "CONSTRUCTED - constructed", "CONSTRUCTED - construído"),
        _l("AS_BUILT - récolé", "AS_BUILT - as-built", "AS_BUILT - as-built", "AS_BUILT - recole"),
        _l("Autre statut", "Other status", "Outro estado"),
    ),
    # -- Zones (par operateur) ---------------------------------------------------
    "zone_drop": (_PLANNED, _STARTED, _CONSTRUCTED, _OTHER_ZONE),
    "zone_distribution": (
        _PLANNED, _STARTED, _CONSTRUCTED, _PARTIALLY_DELIVERED,
        _l("📐 HLD", "📐 HLD", "📐 HLD"),
        _l("📏 LLD", "📏 LLD", "📏 LLD"),
        _l("🏁 Livré", "🏁 Delivered", "🏁 Entregue"),
    ),
    "zone_pop": (
        _PLANNED, _STARTED, _CONSTRUCTED, _PARTIALLY_DELIVERED,
        _OTHER_ZONE,
    ),
    "zone_mro": (
        _l("📋 HLD", "📋 HLD", "📋 HLD"),
        _l("📐 LLD", "📐 LLD", "📐 LLD"),
        _STARTED,
        _l("✅ Livré", "✅ Delivered", "✅ Entregue"),
    ),
    # -- OSIRIS (communes) -------------------------------------------------------
    "frozen_zones": (
        _l("Zones figées en cours", "Current frozen zones", "Zonas congeladas em vigor", "Gel en cours"),
        _l("Zones figées à venir", "Upcoming frozen zones", "Zonas congeladas previstas", "Gel à venir"),
    ),
    "worksites": (
        _l("Chantiers en cours ou à venir", "Current or upcoming worksites", "Obras em curso ou previstas"),
        # QML embarque (repli) jusqu'a la 2.5.9, conserve pour les projets
        # deja charges : chantiers en cours / a venir, urgents P1 (regle mere)
        # puis leurs deux regles filles.
        _l("En cours", "In progress", "Em curso"),
        _l("À venir", "Upcoming", "Previstas"),
        _l("Urgent P1", "Urgent P1", "Urgente P1"),
        _l("en cours", "in progress", "em curso"),
        _l("à venir", "upcoming", "previstas"),
    ),
}

# Relations lues a la place d'une table du catalogue, au meme style
# (bridge_operators.CATALOG_FALLBACKS) : table dont elles prennent les libelles.
LEGEND_TABLE_ALIASES: dict[str, str] = {
    "v_frozen_zones_communs": "frozen_zones",
}

LEGEND_LANGUAGES = ("fr", "en", "pt")


def legend_table(table: str | None) -> str | None:
    """Cle de LEGEND_LABELS pour la table *table* (relation de repli
    comprise), None si la legende de cette table n'est pas traduite."""
    if not table:
        return None
    table = LEGEND_TABLE_ALIASES.get(table, table)
    return table if table in LEGEND_LABELS else None


_LOOKUPS: dict[str, dict[str, dict]] = {}


def legend_lookup(table: str) -> dict[str, dict]:
    """Libelle connu (traductions et alias) -> entree, pour *table*."""
    lookup = _LOOKUPS.get(table)
    if lookup is None:
        lookup = {}
        for entry in LEGEND_LABELS[table]:
            for text in (*(entry[lang] for lang in LEGEND_LANGUAGES), *entry["aliases"]):
                lookup.setdefault(text, entry)
        _LOOKUPS[table] = lookup
    return lookup


def translate_legend_label(table: str, label: str, lang: str) -> str | None:
    """Libelle *label* d'une regle ou categorie de *table* dans *lang*, ou
    None quand le libelle n'est pas connu ou deja dans cette langue."""
    entry = legend_lookup(table).get(label)
    if entry is None:
        return None
    new = entry.get(lang) or entry["en"]
    return None if new == label else new
