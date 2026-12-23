# -*- coding: utf-8 -*-
"""
Constructel Bridge — widget de selection des couches de l'accueil 2.0
(plan 2026-11-18 tache 4, spec § 6.2).

Deux rangees de tuiles (4 tuiles « par operateur », 4 tuiles « commun »)
pilotent un arbre allege : un groupe par tuile et par operateur
(« Zones [Wyre] »), puis un groupe par tuile commune. L'arbre fait foi : les
tuiles n'en sont que le resume (« on » / « partial » / « off » / « done » /
« disabled », calcule par bridge_presets.tile_state). Les couches deja
chargees sont grisees ET jamais rendues par selection() (decision T9-c2b : en
Qt, la case d'un groupe se propage jusqu'aux enfants desactives ; le filtre
porte sur « deja chargee », pas sur la case). Idem pour les fonds de plan.

selection() ne contient jamais v_form_lists ni docs_elements : le plan de
chargement (LayerSelection.load_plan) les ajoute.

2.1 : un groupe par projet metier coche (set_projets), entre les groupes
d'operateur et les groupes communs ; cles ``("projet:<CODE>", table)``,
jamais en collision avec un schema d'operateur ni ``None``. Les projets
metier n'entrent ni dans les tuiles ni dans leur etat.
"""

from __future__ import annotations

from typing import Callable, Dict, Iterable, Optional, Sequence, Tuple

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .bridge_home_style import TILE_STATE, set_role, set_state, uppercase
from .bridge_operators import OperatorInfo
from .bridge_presets import (
    COMMON_TILES,
    EXPERT_KEYS,
    OPERATOR_TILES,
    STATE_DISABLED,
    STATE_DONE,
    STATE_ON,
    STATE_PARTIAL,
    TILE_LAYERS,
    LayerSelection,
    selection_from_tiles,
    tile_keys,
    tile_state,
)
from . import bridge_project_init as _project_init
from .bridge_project_init import (
    AUTO_BASEMAP_KEY,
    BASEMAPS,
    LAYER_CATALOG,
    _detect_existing_basemaps,
    catalog_for,
    existing_by_schema,
    existing_projet_tables,
)
from .bridge_projets import projet_layer_schemas
from .i18n import get_language, tr
from .i18n.layer_translations import LAYER_DISPLAY_NAMES, LAYER_TREE_LABELS

# K11 : un appel tr LITTERAL par cle (releve par les tests i18n).
_TILE_NAMES = {
    "zones": lambda: tr("home.tile.zones"),
    "genie_civil": lambda: tr("home.tile.genie_civil"),
    "cables": lambda: tr("home.tile.cables"),
    "demand_points": lambda: tr("home.tile.demand_points"),
    "chantier": lambda: tr("home.tile.chantier"),
    "osiris": lambda: tr("home.tile.osiris"),
    "cadastre": lambda: tr("home.tile.cadastre"),
    "urbanisme": lambda: tr("home.tile.urbanisme"),
}
_ROW_TITLES = {
    "operator": lambda: tr("home.row_operator"),
    "common": lambda: tr("home.row_common"),
}
_ROW_TILES = {"operator": OPERATOR_TILES, "common": COMMON_TILES}
_TILE_ICONS = {
    "zones": "🗺", "genie_civil": "🚧", "cables": "🔌", "demand_points": "📍",
    "chantier": "🏗", "osiris": "📋", "cadastre": "🏠", "urbanisme": "🏛",
}
_PARTIAL_MARK = "◪"
_LOADED_MARK = "✔"

Key = Tuple[Optional[str], str]     # (schema operateur ou None si commune, cle du catalogue)
PROJET_KEY_PREFIX = "projet:"       # 2.1 : ("projet:<CODE>", table)


def projet_tree_key(code: str) -> str:
    return PROJET_KEY_PREFIX + code


def _projet_code(schema) -> Optional[str]:
    if isinstance(schema, str) and schema.startswith(PROJET_KEY_PREFIX):
        return schema[len(PROJET_KEY_PREFIX):]
    return None


def _layer_label(entry: tuple) -> str:
    """Libelle court et accentue d'une couche dans la langue courante :
    LAYER_TREE_LABELS (indexe par la cle du catalogue, toutes les couches),
    sinon celui du renommage des couches du projet (LAYER_DISPLAY_NAMES,
    indexe par la table), sinon le libelle francais du catalogue."""
    lang = get_language()
    for names in (LAYER_TREE_LABELS.get(entry[0]), LAYER_DISPLAY_NAMES.get(entry[3])):
        if names:
            return names.get(lang) or names.get("en") or entry[6]
    return entry[6]


def layers_text(count: int) -> str:
    """« 1 couche » ou « N couches » (singulier pour 1 seulement)."""
    return tr("home.tile_layer_one") if count == 1 else tr("home.tile_layers", count=count)


def step_number_label(number: str) -> QLabel:
    """Numero d'etape (1 / 2 / 3), hors traduction, dans une pastille ronde
    aux couleurs de surbrillance de la palette, devant le titre."""
    label = QLabel(number)
    set_role(label, "badge")
    return label


def step_title_label(title: str) -> QLabel:
    """Titre d'etape, en majuscules grasses (par la police : le texte reste
    la traduction)."""
    label = QLabel(title)
    set_role(label, "stepTitle")
    uppercase(label)
    return label


def step_header(number: str, title: str) -> QHBoxLayout:
    """Ligne d'en-tete d'une etape : pastille, titre, ressort ; l'appelant
    ajoute a droite ce qui accompagne l'etape (menu, case)."""
    header = QHBoxLayout()
    header.setSpacing(8)
    header.addWidget(step_number_label(number))
    header.addWidget(step_title_label(title))
    header.addStretch()
    return header


def panel(parent=None) -> QFrame:
    """Cadre d'une etape : bordure discrete et fond de la palette (role
    ``panel`` de la feuille de style de l'accueil)."""
    frame = QFrame(parent)
    set_role(frame, "panel")
    return frame



def _basemap_text(bm: dict) -> str:
    """Libelle affiche d'un fond de plan : le fond automatique est traduit,
    les autres gardent leur nom (nom propre, aussi nom de la couche)."""
    return tr("init.basemap_auto") if bm["key"] == AUTO_BASEMAP_KEY else bm["name"]


def _basemap_group_text(bm: dict) -> str:
    return tr("init.basemap_group_auto") if bm["key"] == AUTO_BASEMAP_KEY else bm.get("group", "Autres")


class _Group:
    """Groupe de l'arbre : tuile, operateur (None si commune) et ses couches
    encore a charger (les couches deja chargees ne comptent pas)."""

    def __init__(self, item, tile: Optional[str], label: Optional[str], loadable: list, core: list,
                 projet=None):
        self.item = item
        self.tile = tile              # None pour un groupe de projet metier
        self.label = label
        self.loadable = loadable      # [QTreeWidgetItem] cochables, expert compris
        self.core = core              # idem hors couches expert : le denominateur du compteur
        self.projet = projet          # 2.1 : ProjetInfo d'un groupe de projet metier


class LayerSelectionWidget(QWidget):
    """Tuiles « par operateur » / « commun », arbre des couches, fonds de plan
    et « Appliquer les styles de la base » (voir la docstring du module).

    ``on_change`` est appele apres tout changement de case (couche, groupe,
    tuile, ligne, fond de plan, styles), une seule fois par action."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.on_change: Optional[Callable[[], None]] = None
        self._operators: Tuple[OperatorInfo, ...] = ()
        self._existing: Dict[Optional[str], set] = {None: set()}
        self._expert = False
        self._items: Dict[Key, QTreeWidgetItem] = {}
        self._tiles: Dict[str, QToolButton] = {}
        self._row_buttons: Dict[str, Tuple[QPushButton, QPushButton]] = {}
        self._groups: list = []
        self._group_of: Dict[int, _Group] = {}  # id(element de groupe) -> groupe
        self._chips: list = []          # pastilles des operateurs coches (rangee « Par operateur »)
        # « Aucun » : choix des tuiles operateur mis de cote, repris quand un
        # operateur est de nouveau coche (§ 7) ; None sinon.
        self._operator_memory: Optional[Tuple[list, set]] = None
        self._basemap_items: Dict[str, QTreeWidgetItem] = {}
        self._existing_basemaps = _detect_existing_basemaps()
        # 2.1 : projets metier coches et tables deja chargees (projet ou schema du registre, 2.2).
        self._projets: tuple = ()
        self._projet_existing: set = set()
        self._build_ui()
        self.set_operators(())

    # -- construction ------------------------------------------------------------------

    def _build_ui(self):
        # Tuiles : un bloc a part (tiles_panel), que la page place dans le cadre
        # de son etape 2 ; le widget lui-meme porte l'etape 3 (en-tete et arbre).
        # Grille : a gauche le titre de la rangee, ses pastilles et « tout · rien »,
        # puis quatre tuiles de largeurs egales qui remplissent la rangee.
        self._tiles_panel = QWidget()
        grid = QGridLayout(self._tiles_panel)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        for line, row in enumerate(("operator", "common")):
            side = QVBoxLayout()
            side.setSpacing(2)
            title = QLabel(_ROW_TITLES[row]())
            title.setStyleSheet("font-weight: bold;")
            side.addWidget(title)
            if row == "operator":
                self._chips_layout = QHBoxLayout()
                self._chips_layout.setSpacing(3)
                side.addLayout(self._chips_layout)
            links = QHBoxLayout()
            links.setSpacing(0)
            btn_all = QPushButton(tr("home.row_all"))
            btn_none = QPushButton(tr("home.row_none"))
            dot = QLabel("·")
            set_role(dot, "muted")
            for button in (btn_all, btn_none):
                set_role(button, "link")
            btn_all.clicked.connect(lambda _checked=False, r=row: self.set_row(r, True))
            btn_none.clicked.connect(lambda _checked=False, r=row: self.set_row(r, False))
            links.addWidget(btn_all)
            links.addWidget(dot)
            links.addWidget(btn_none)
            links.addStretch()
            side.addLayout(links)
            side.addStretch()
            self._row_buttons[row] = (btn_all, btn_none)
            grid.addLayout(side, line, 0)

            for column, tile in enumerate(_ROW_TILES[row], start=1):
                button = QToolButton()
                button.setCheckable(True)
                set_role(button, "tile")
                button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
                button.clicked.connect(lambda _checked=False, t=tile: self.toggle_tile(t))
                grid.addWidget(button, line, column)
                self._tiles[tile] = button
        for column in range(1, 5):
            grid.setColumnStretch(column, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._tree = QTreeWidget()
        self._tree.setObjectName("bridgeLayers")
        self._tree.setHeaderHidden(True)
        self._tree.setRootIsDecorated(True)
        self._tree.itemChanged.connect(self._on_item_changed)
        # Etape 3 « Couches » : l'entete porte aussi la case « Afficher toutes les couches ».
        header = step_header("3", tr("home.step_layers"))
        self._chk_expert = QCheckBox(tr("home.show_expert"))
        self._chk_expert.toggled.connect(self.set_show_expert)
        header.addWidget(self._chk_expert)
        layout.addLayout(header)
        layout.addWidget(self._tree)

        # Fonds de plan et styles : un bloc a part, que la page place dans sa
        # ligne « Options » repliable (options_panel). Sans parent : jamais
        # affiche tant que personne ne le place dans une mise en page.
        self._options = QWidget()
        options_layout = QVBoxLayout(self._options)
        basemap_box = QGroupBox(tr("init.group_basemaps"))
        basemap_layout = QVBoxLayout(basemap_box)
        self._basemap_tree = QTreeWidget()
        self._basemap_tree.setHeaderHidden(True)
        self._basemap_tree.setRootIsDecorated(True)
        self._fill_basemaps()
        self._basemap_tree.itemChanged.connect(lambda _item, _column=0: self._notify())
        basemap_layout.addWidget(self._basemap_tree)
        options_layout.addWidget(basemap_box)
        self._chk_styles = QCheckBox(tr("init.apply_styles"))
        self._chk_styles.setChecked(True)
        self._chk_styles.toggled.connect(lambda _checked=False: self._notify())
        options_layout.addWidget(self._chk_styles)

    def _fill_basemaps(self):
        basemap_groups = {}
        for bm in BASEMAPS:
            grp_name = _basemap_group_text(bm)
            if grp_name not in basemap_groups:
                gi = QTreeWidgetItem(self._basemap_tree, [grp_name])
                gi.setFlags(gi.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
                gi.setCheckState(0, Qt.CheckState.Unchecked)
                gi.setExpanded(True)
                basemap_groups[grp_name] = gi

            already = bm["key"] in self._existing_basemaps
            label = _basemap_text(bm)
            item = QTreeWidgetItem(basemap_groups[grp_name], [label + (f"  {_LOADED_MARK}" if already else "")])
            if already:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(0, Qt.CheckState.Unchecked)
                item.setToolTip(0, tr("init.already_loaded"))
                item.setDisabled(True)
            else:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(0, Qt.CheckState.Checked if bm.get("default") else Qt.CheckState.Unchecked)
            if bm["key"] == AUTO_BASEMAP_KEY and not already:
                item.setToolTip(0, tr("init.basemap_auto_tip"))
            item.setData(0, Qt.ItemDataRole.UserRole, bm["key"])
            self._basemap_items[bm["key"]] = item

    # -- arbre -------------------------------------------------------------------------

    @property
    def _schemas(self) -> list:
        return [operator.schema for operator in self._operators]

    def _is_loaded(self, schema: Optional[str], key: str) -> bool:
        if _projet_code(schema) is not None:
            return key in self._projet_existing
        return key in self._existing.get(schema, ())

    def _read_projet_existing(self) -> None:
        self._projet_existing = existing_projet_tables(_project_init.QgsProject.instance(),
                                                       projet_layer_schemas(self._projets))

    def _checked_keys(self) -> set:
        return {k for k, item in self._items.items()
                if not self._is_loaded(*k) and item.checkState(0) == Qt.CheckState.Checked}

    def _rebuild_tree(self, checked: Iterable[Key] = ()):
        """(Re)construit l'arbre ; les cases de *checked* encore presentes et
        non chargees sont recochees. Appelant : signaux de l'arbre bloques."""
        checked = set(checked)
        self._tree.clear()
        self._items, self._groups, self._group_of = {}, [], {}
        for operator in self._operators:
            catalog = {entry[0]: entry for entry in catalog_for(operator.schema)}
            for tile in OPERATOR_TILES:
                self._add_group(tile, operator.schema, operator.label, catalog, checked)
        for projet in self._projets:
            self._add_projet_group(projet, checked)
        common = {entry[0]: entry for entry in LAYER_CATALOG}
        for tile in COMMON_TILES:
            self._add_group(tile, None, None, common, checked)

    def _add_projet_group(self, projet, checked: set):
        """Groupe d'un projet metier : ses couches declarees, dans l'ordre du
        registre, libelle du registre (jamais traduit), infobulle <schema>.<table>
        (schema du registre, 2.2)."""
        schema = projet_tree_key(projet.code)
        group_item = QTreeWidgetItem(self._tree, [""])
        group_item.setCheckState(0, Qt.CheckState.Unchecked)
        loadable = []
        for entry in projet.layers:
            loaded = self._is_loaded(schema, entry.table)
            item = QTreeWidgetItem(group_item, [entry.label + (f"  {_LOADED_MARK}" if loaded else "")])
            item.setData(0, Qt.ItemDataRole.UserRole, entry.table)
            item.setCheckState(0, Qt.CheckState.Unchecked)
            if loaded:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
                item.setToolTip(0, f"{entry.schema}.{entry.table} — {tr('init.already_loaded')}")
                item.setDisabled(True)
            else:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setToolTip(0, f"{entry.schema}.{entry.table}")
                if (schema, entry.table) in checked:
                    item.setCheckState(0, Qt.CheckState.Checked)
                loadable.append(item)
            self._items[(schema, entry.table)] = item
        group = _Group(group_item, None, projet.label, loadable, list(loadable), projet=projet)
        if loadable:
            group_item.setFlags(group_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        else:
            group_item.setFlags(group_item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            group_item.setDisabled(True)
        group_item.setExpanded(bool(loadable))
        self._groups.append(group)
        self._group_of[id(group_item)] = group

    def _add_group(self, tile: str, schema: Optional[str], label: Optional[str], catalog: dict, checked: set):
        group_item = QTreeWidgetItem(self._tree, [""])
        group_item.setCheckState(0, Qt.CheckState.Unchecked)
        loadable, core = [], []
        for key in (k for k in TILE_LAYERS[tile] if k in tile_keys(tile, self._expert)):
            entry = catalog[key]
            loaded = self._is_loaded(schema, key)
            item = QTreeWidgetItem(group_item, [_layer_label(entry) + (f"  {_LOADED_MARK}" if loaded else "")])
            item.setData(0, Qt.ItemDataRole.UserRole, key)
            item.setCheckState(0, Qt.CheckState.Unchecked)
            if loaded:
                # Deja chargee : grisee et decochee, jamais selectionnee (T9-c2b)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
                item.setToolTip(0, f"{entry[2]}.{entry[3]} — {tr('init.already_loaded')}")
                item.setDisabled(True)
            else:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setToolTip(0, f"{entry[2]}.{entry[3]}")
                if (schema, key) in checked:
                    item.setCheckState(0, Qt.CheckState.Checked)
                loadable.append(item)
                if key not in EXPERT_KEYS:
                    core.append(item)
            self._items[(schema, key)] = item
        group = _Group(group_item, tile, label, loadable, core)
        if loadable:
            group_item.setFlags(group_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        else:
            group_item.setFlags(group_item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            group_item.setDisabled(True)
        group_item.setExpanded(bool(loadable))     # groupe entierement charge : replie
        self._groups.append(group)
        # Cle id() : QTreeWidgetItem n'est pas hachable sous PyQt (2.0.1) ;
        # le dictionnaire est vide a chaque reconstruction de l'arbre.
        self._group_of[id(group_item)] = group

    def _refresh(self):
        """Legendes et cases des groupes, texte et etat des tuiles. Appelant :
        signaux de l'arbre bloques."""
        for group in self._groups:
            if group.projet is not None:
                caption = group.projet.label
            else:
                name = _TILE_NAMES[group.tile]()
                caption = f"{name}  [{group.label}]" if group.label else name
            if group.core:
                # R10 : une couche expert n'est comptee ni au numerateur ni au denominateur
                # (« 5/4 » serait illisible) ; la case du groupe suit les memes couches.
                ticked = sum(item.checkState(0) == Qt.CheckState.Checked for item in group.core)
                caption += f"  {ticked}/{len(group.core)}"
                state = (Qt.CheckState.Checked if ticked == len(group.core) else
                         Qt.CheckState.PartiallyChecked if ticked else Qt.CheckState.Unchecked)
            else:
                caption += "  " + tr("home.group_loaded")
                state = Qt.CheckState.Unchecked
            group.item.setText(0, caption)
            group.item.setCheckState(0, state)
        states = self.tile_states()
        for tile, button in self._tiles.items():
            state = states[tile]
            second = (tr("home.tile_done") if state == STATE_DONE
                      else layers_text(len(tile_keys(tile))))     # R10 : jamais d'expert
            head = f"{_TILE_ICONS[tile]} {_TILE_NAMES[tile]()}"
            if state == STATE_PARTIAL:
                head = f"{_PARTIAL_MARK} {head}"
            button.setText(f"{head}\n{second}")
            button.setToolTip(", ".join(self._tile_labels(tile)))
            button.setEnabled(state not in (STATE_DISABLED, STATE_DONE))
            button.setChecked(state == STATE_ON)
            set_state(button, TILE_STATE, state)        # partielle : cadre tirete (feuille de style)
        for button in self._row_buttons["operator"]:
            button.setEnabled(bool(self._schemas))

    def _tile_labels(self, tile: str) -> list:
        catalog = {entry[0]: entry for entry in LAYER_CATALOG}
        return [_layer_label(catalog[key]) for key in TILE_LAYERS[tile] if key in tile_keys(tile, self._expert)]

    def _mutate(self, change: Callable[[], None]):
        """Applique *change* sur l'arbre signaux bloques, remet les legendes
        et les tuiles a jour, puis previent ``on_change`` (une fois)."""
        blocked = self._tree.blockSignals(True)
        try:
            change()
            self._refresh()
        finally:
            self._tree.blockSignals(blocked)
        self._notify()

    def _notify(self):
        if self.on_change is not None:
            self.on_change()

    def _on_item_changed(self, item, _column=0):
        """Case cochee par l'utilisateur : une case de groupe se propage a ses
        couches cochables."""
        group = self._group_of.get(id(item))

        def change():
            if group is not None:
                state = item.checkState(0)
                if state == Qt.CheckState.Checked:
                    for child in group.core:           # comme une tuile : jamais les couches expert
                        child.setCheckState(0, state)
                elif state == Qt.CheckState.Unchecked:
                    for child in group.loadable:
                        child.setCheckState(0, state)

        self._mutate(change)

    # -- operateurs, tuiles, selection -----------------------------------------------------

    def set_operators(self, operators: Sequence[OperatorInfo]) -> None:
        """Reconstruit l'arbre pour *operators* (un groupe par tuile et par
        operateur, puis les tuiles communes) et relit ce qui est deja charge.
        Les couches cochees restent cochees ; une tuile entierement cochee
        s'etend aux operateurs ajoutes."""
        full = [tile for tile, state in self.tile_states().items() if state == STATE_ON]
        kept = self._checked_keys()
        operators = tuple(operators)
        if self._operators and not operators:
            # « Aucun » : la rangee est grisee et decochee, son choix mis de cote.
            self._operator_memory = ([t for t in full if t in OPERATOR_TILES],
                                     {k for k in kept if k[0] is not None})
        elif operators and not self._operators and self._operator_memory is not None:
            # Un operateur de nouveau coche : ses tuiles reprennent le dernier choix.
            memory_full, memory_keys = self._operator_memory
            self._operator_memory = None
            full = full + [t for t in memory_full if t not in full]
            kept = kept | memory_keys
        self._operators = operators
        self._existing = existing_by_schema(self._schemas)
        self._read_projet_existing()
        self._refresh_chips()

        def change():
            self._rebuild_tree(kept)
            for tile in full:
                self._check_tile(tile, True)

        self._mutate(change)

    def _refresh_chips(self) -> None:
        """Une pastille par operateur coche, dans l'ordre, sur la rangee
        « Par operateur »."""
        for chip in self._chips:
            self._chips_layout.removeWidget(chip)
            chip.hide()
            chip.deleteLater()
        self._chips = []
        for operator in self._operators:
            # Pastille : cadre aux couleurs palette(...) de la feuille de style
            # de l'accueil (role « chip »), jamais de fond code en dur.
            chip = QLabel(operator.label)
            set_role(chip, "chip")
            self._chips_layout.addWidget(chip)
            self._chips.append(chip)

    def set_projets(self, projets) -> None:
        """Groupes des projets metier coches (2.1) : un projet ajoute a toutes
        ses couches non chargees cochees, un projet retire perd son groupe et
        ses cases, les autres cases restent ; un seul ``on_change``."""
        projets = tuple(projets)
        before = {p.code for p in self._projets}
        kept = {k for k in self._checked_keys()
                if _projet_code(k[0]) is None or _projet_code(k[0]) in {p.code for p in projets}}
        for projet in projets:
            if projet.code not in before:
                kept |= {(projet_tree_key(projet.code), entry.table) for entry in projet.layers}
        self._projets = projets
        self._read_projet_existing()
        self._mutate(lambda: self._rebuild_tree(kept))

    def projets(self) -> tuple:
        return self._projets

    def loaded_projet_tables(self) -> frozenset:
        """Tables des projets metier deja chargees, dans projet ou dans le
        schema du registre (relues du projet)."""
        self._read_projet_existing()
        return frozenset(self._projet_existing)

    def projet_done(self, code: str) -> bool:
        """True si toutes les couches du projet metier sont deja chargees."""
        for projet in self._projets:
            if projet.code == code:
                return all(entry.table in self._projet_existing for entry in projet.layers)
        return False

    def operator_chips(self) -> list:
        """Libelles des pastilles affichees."""
        return [chip.text() for chip in self._chips]

    def _tile_items(self, tile: str, expert: bool = False) -> list:
        keys = tile_keys(tile, expert)
        schemas = self._schemas if tile in OPERATOR_TILES else [None]
        return [self._items[(schema, key)] for schema in schemas for key in TILE_LAYERS[tile]
                if key in keys and (schema, key) in self._items and not self._is_loaded(schema, key)]

    def _check_tile(self, tile: str, checked: bool):
        """Coche (couches hors expert) ou decoche (toutes, expert compris) les
        couches de *tile*. Appelant : signaux de l'arbre bloques."""
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for item in self._tile_items(tile, expert=not checked):
            item.setCheckState(0, state)

    def toggle_tile(self, tile: str) -> None:
        """Tuile « on » -> tout decocher ; sinon tout cocher (couches expert
        exclues). Sans effet sur une tuile « done » ou « disabled »."""
        state = self.tile_states()[tile]
        if state in (STATE_DISABLED, STATE_DONE):
            return
        self._mutate(lambda: self._check_tile(tile, state != STATE_ON))

    def set_row(self, row: str, checked: bool) -> None:
        """Coche ou decoche toutes les tuiles d'une rangee (``"operator"`` ou
        ``"common"``)."""
        def change():
            for tile in _ROW_TILES[row]:
                self._check_tile(tile, checked)

        self._mutate(change)

    def set_tiles(self, tiles: Iterable[str]) -> None:
        """Selection issue des seules *tiles* (remplace la selection)."""
        self.apply_selection(self._selection_of(tiles))

    def _selection_of(self, tiles: Iterable[str]) -> LayerSelection:
        """Selection des tuiles ; les projets metier coches sont gardes (ils
        ne dependent pas des tuiles)."""
        tiled = selection_from_tiles(tiles, self._schemas, self._existing)
        return LayerSelection(tiled.per_operator, tiled.common, self.selection().projet)

    def apply_selection(self, selection: LayerSelection) -> None:
        """Remplace la selection : seules les couches de *selection* sont
        cochees (operateurs absents et couches deja chargees ignores). Une
        couche expert de la selection fait afficher les couches expert."""
        wanted_expert = any(key in EXPERT_KEYS for keys in (*selection.per_operator.values(), selection.common)
                            for key in keys)
        if wanted_expert and not self._expert:
            self._set_expert(True)

        def change():
            for (schema, key), item in self._items.items():
                if self._is_loaded(schema, key):
                    continue
                code = _projet_code(schema)
                if code is not None:
                    keys = selection.projet.get(code, ())
                elif schema is None:
                    keys = selection.common
                else:
                    keys = selection.per_operator.get(schema, ())
                item.setCheckState(0, Qt.CheckState.Checked if key in keys else Qt.CheckState.Unchecked)

        self._mutate(change)

    def selection(self) -> LayerSelection:
        """Couches cochees, jamais celles deja chargees (T9-c2b : le filtre
        porte sur « deja chargee », pas sur la case), jamais v_form_lists ni
        docs_elements (ajoutes par le plan de chargement)."""
        checked = self._checked_keys()
        projet: Dict[str, set] = {}
        for s, key in checked:
            code = _projet_code(s)
            if code is not None:
                projet.setdefault(code, set()).add(key)
        return LayerSelection(
            {schema: frozenset(key for s, key in checked if s == schema) for schema in self._schemas},
            frozenset(key for s, key in checked if s is None),
            {code: frozenset(tables) for code, tables in projet.items()},
        )

    def tile_states(self) -> Dict[str, str]:
        selection = self.selection()
        return {tile: tile_state(tile, selection, self._schemas, self._existing)
                for tile in (*OPERATOR_TILES, *COMMON_TILES)}

    def set_show_expert(self, show: bool) -> None:
        """Montre ou cache les couches expert (jamais cochees par une tuile).
        Cacher une couche expert cochee la decoche."""
        show = bool(show)
        if show == self._expert:
            return
        self._set_expert(show)
        self._mutate(lambda: None)

    def _set_expert(self, show: bool):
        """Change l'affichage expert sans prevenir ``on_change`` : l'arbre est
        reconstruit, la case du widget alignee."""
        self._expert = show
        if self._chk_expert.isChecked() != show:
            self._chk_expert.setChecked(show)      # rappelle set_show_expert : sans effet (meme valeur)
        kept = self._checked_keys()
        blocked = self._tree.blockSignals(True)
        try:
            self._rebuild_tree(kept)
        finally:
            self._tree.blockSignals(blocked)

    # -- fonds de plan et styles (inchanges depuis 1.9) --------------------------------------

    def tiles_panel(self) -> QWidget:
        """Bloc des deux rangees de tuiles, a placer par l'appelant dans le
        cadre de son etape 2 (comme ``options_panel``). A desactiver avec le
        widget : il n'en est pas l'enfant."""
        return self._tiles_panel

    def options_panel(self) -> QWidget:
        """Bloc « fonds de plan + appliquer les styles », a placer par
        l'appelant dans sa propre mise en page (ligne « Options » de la page
        de chargement). ``selected_basemaps`` / ``want_styles`` le lisent
        toujours ici."""
        return self._options

    def selected_basemaps(self) -> set:
        """Cles des fonds de plan coches, sans ceux deja charges."""
        return {key for key, item in self._basemap_items.items()
                if key not in self._existing_basemaps and item.checkState(0) == Qt.CheckState.Checked}

    def want_basemap(self) -> bool:
        return bool(self.selected_basemaps())

    def want_styles(self) -> bool:
        return self._chk_styles.isChecked()

    def set_basemaps(self, keys: Iterable[str]) -> None:
        """Coche exactement les fonds de plan *keys* (ceux deja charges restent
        gris et decoches) ; un seul ``on_change``."""
        keys = set(keys)
        blocked = self._basemap_tree.blockSignals(True)
        try:
            for key, item in self._basemap_items.items():
                if key in self._existing_basemaps:
                    continue
                item.setCheckState(0, Qt.CheckState.Checked if key in keys else Qt.CheckState.Unchecked)
        finally:
            self._basemap_tree.blockSignals(blocked)
        self._notify()

    def set_want_styles(self, wanted: bool) -> None:
        self._chk_styles.setChecked(bool(wanted))
