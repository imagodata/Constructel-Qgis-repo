"""Bridge 2.5 : bascule « Filtrer OSIRIS sur l'emprise du projet ».

Relie la logique pure de bridge_osiris_filter au projet QGIS courant, a
l'action du menu et a la barre de messages. Aucun widget cree ici sauf la
QAction (``create_toggle_action``), ce qui garde le module testable avec des
doublures et sous vrai Qt (smoke_real_qt).

Regles (spec § 4, revue du 07/12) :
  * A : un filtre du Bridge ne laisse jamais la personne coincee -- reparation
    d'office sur une base sans la colonne, bascule visible et decochable tant
    qu'un filtre du Bridge existe ;
  * B : un passage implicite ne retire jamais un filtre pour une raison
    d'emprise ;
  * C : barre de messages seulement sur un clic (et pour une reparation) ;
  * D : un filtre vide a la main n'est pas repose en implicite ;
  * E : une couche en edition est ajustee a la fin de l'edition.
Jamais bloquant : chaque point d'entree attrape et journalise.
"""
from __future__ import annotations

from typing import Callable, Iterable, Optional

from .bridge_operators import parse_operator_labels, parse_project_operators
from .bridge_osiris_filter import (
    ALREADY,
    APPLIED,
    EDITING,
    NO_COLUMN,
    PLAN_NO_FOOTPRINT,
    PLAN_NO_OPERATOR,
    PLAN_READY,
    PLAN_UNAVAILABLE,
    PROJECT_KEY,
    PROJECT_SCOPE,
    REFUSED,
    REMOVED,
    REPAIRED,
    USER_FILTER,
    ApplyReport,
    BaseInfo,
    FilterPlan,
    LayerContext,
    apply_to_layers,
    has_bridge_filter,
    is_osiris_filter_layer,
    osiris_table_of,
    parse_enabled,
    plan_for,
)
from .i18n import tr

LEVEL_INFO = "info"
LEVEL_WARNING = "warning"
LEVEL_SUCCESS = "success"
_SEP = ", "


class OsirisFilterController:
    """*project_getter* : projet QGIS courant ; *base_getter* : ``BaseInfo``
    de la base connectee, None hors connexion Bridge (rien n'est alors
    repare ni pose) ; *push(level, text)* : barre de messages ; *log(text)* :
    journal ; *reload_base()* : relit la vue avant un clic d'activation ;
    *same_base(layer)* : la couche lit la base connectee (sinon jamais
    reparee) ; *remove_source_sql(layer)* : retire le ``sql=`` d'une couche
    invalide (QGIS y refuse setSubsetString) ; *defer(fn)* : rappel differe
    (QTimer.singleShot(0, ...)) qui regroupe les avertissements de reparation
    d'une lecture de projet en un seul message (sans : immediat)."""

    def __init__(self, project_getter: Callable, base_getter: Callable[[], Optional[BaseInfo]],
                 push: Callable[[str, str], None], log: Callable[[str], None], *,
                 reload_base: Optional[Callable[[], None]] = None,
                 same_base: Optional[Callable[[object], bool]] = None,
                 remove_source_sql: Optional[Callable[[object], bool]] = None,
                 defer: Optional[Callable[[Callable[[], None]], None]] = None):
        self._project = project_getter
        self._base = base_getter
        self._push = push
        self._log = log
        self._reload_base = reload_base
        self._same_base = same_base
        self._remove_source_sql = remove_source_sql
        self._action = None
        self._menu = None
        self._updating = False
        self._defer = defer
        self._watched: dict = {}   # id de couche -> (couche, slot, explicite)
        self._pending_repaired: list = []   # noms a citer dans le prochain avertissement
        self._flush_scheduled = False

    # -- etat --------------------------------------------------------------------------

    def bind_action(self, action, menu=None) -> None:
        self._action = action
        if menu is not None:
            self._menu = menu
        self.refresh_action()

    def bind_menu(self, menu) -> None:
        self._menu = menu
        self.refresh_action()

    def unbind_action(self) -> None:
        self._action = None
        self._menu = None

    def unload(self) -> None:
        """Debranche les attentes de fin d'edition et oublie l'action."""
        self.forget_watched()
        self._pending_repaired = []
        self.unbind_action()

    def forget_watched(self) -> None:
        """Debranche et oublie toutes les attentes de fin d'edition
        (QgsProject.cleared, dechargement) : un projet rouvert garde les
        memes identifiants de couche, mais pas les memes objets."""
        watched, self._watched = self._watched, {}
        for layer, slot, _explicit in watched.values():
            _disconnect(layer, slot)

    def enabled(self) -> bool:
        """Etat memorise dans le projet (desactive par defaut, decision 1)."""
        raw, _found = self._project().readEntry(PROJECT_SCOPE, PROJECT_KEY, "")
        return parse_enabled(raw)

    def _base_info(self) -> Optional[BaseInfo]:
        try:
            return self._base()
        except Exception as exc:  # noqa: BLE001
            self._log(f"Filtre OSIRIS : etat de la base illisible ({exc})")
            return None

    def plan(self, base: Optional[BaseInfo] = None) -> FilterPlan:
        project = self._project()
        operators = parse_project_operators(project.readEntry("bridge", "operator", "")[0])
        labels = parse_operator_labels(project.readEntry("bridge", "operator_labels", "")[0])
        if base is None:
            base = self._base_info()
        return plan_for(operators, base.statuses if base is not None else None, labels)

    def _is_bridge_project(self) -> bool:
        project = self._project()
        operator = project.readEntry("bridge", "operator", "")[0]
        version = project.readEntry("bridge", "version", "")[0]
        return bool(operator or version)

    def _osiris_layers(self) -> list:
        return [ly for ly in self._project().mapLayers().values() if is_osiris_filter_layer(ly)]

    def _bridge_filtered(self) -> list:
        return [ly for ly in self._osiris_layers() if has_bridge_filter(ly)]

    def _context_for(self, base: Optional[BaseInfo], wanted: Optional[str], explicit: bool):
        def context(layer) -> LayerContext:
            column, repair = None, False
            if base is not None and self._same(layer):
                column = osiris_table_of(layer) in base.column_tables
                repair = True
            return LayerContext(wanted, explicit, column, repair, self._remove_source_sql)
        return context

    def _same(self, layer) -> bool:
        if self._same_base is None:
            return True
        try:
            return bool(self._same_base(layer))
        except Exception:  # noqa: BLE001
            return False

    # -- action ------------------------------------------------------------------------

    def refresh_action(self) -> None:
        """Etat de la bascule (regle A.3) : visible si la vue est lisible OU
        si un filtre du Bridge est pose ; cliquable si un operateur a une
        emprise OU si un filtre du Bridge est pose (pour pouvoir le retirer) ;
        cochee si active ou si un filtre du Bridge est pose. Jamais d'exception."""
        try:
            self._refresh_action()
        except Exception as exc:  # noqa: BLE001 -- objet Qt detruit, etat illisible
            self._log(f"Filtre OSIRIS : bascule non mise a jour ({exc})")
        finally:
            self._updating = False

    def _refresh_action(self) -> None:
        action = self._action
        if action is None:
            return
        try:
            plan = self.plan()
            filtered = bool(self._bridge_filtered())
            enabled = self.enabled()
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : etat illisible ({exc})")
            plan, filtered, enabled = FilterPlan(PLAN_UNAVAILABLE), False, False
        ready = plan.state == PLAN_READY
        visible = plan.state != PLAN_UNAVAILABLE or filtered
        self._updating = True
        action.setVisible(visible)
        action.setEnabled(ready or filtered)
        action.setChecked(filtered or (ready and enabled))
        if ready:
            action.setText(tr("osiris_filter.action"))
            action.setToolTip(tr("osiris_filter.tooltip", operators=_SEP.join(plan.with_footprint) or "-"))
        elif plan.state == PLAN_NO_OPERATOR:
            action.setText(tr("osiris_filter.action_no_operator"))
            action.setToolTip(tr("osiris_filter.tooltip_uncheck") if filtered else tr("osiris_filter.tooltip_no_operator"))
        elif plan.state == PLAN_NO_FOOTPRINT:
            names = _SEP.join(plan.without_footprint)
            action.setText(tr("osiris_filter.action_no_footprint", operators=names))
            action.setToolTip(tr("osiris_filter.tooltip_uncheck") if filtered
                              else tr("osiris_filter.tooltip_no_footprint", operators=names))
        else:
            action.setText(tr("osiris_filter.action_unavailable"))
            action.setToolTip(tr("osiris_filter.tooltip_uncheck"))
        self._updating = False
        menu = self._menu
        if menu is not None:
            set_tips = getattr(menu, "setToolTipsVisible", None)
            if callable(set_tips):
                set_tips(bool(visible))

    def on_toggled(self, checked) -> None:
        """Clic sur la bascule. Activer : vue relue, etat ecrit, filtre pose
        partout (exclusions effacees). Desactiver : etat ecrit, filtres du
        Bridge retires, sans avoir besoin de la vue."""
        if self._updating:
            return  # setChecked de refresh_action, pas un clic
        try:
            if checked:
                self._enable()
            else:
                self._disable()
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : bascule impossible ({exc})")
            self._push(LEVEL_WARNING, tr("osiris_filter.refused", names="-"))
        finally:
            self.refresh_action()

    def _enable(self) -> None:
        if self._reload_base is not None:
            try:
                self._reload_base()
            except Exception as exc:  # noqa: BLE001 -- etat lu a la connexion garde
                self._log(f"Filtre OSIRIS : vue non relue ({exc})")
        base = self._base_info()
        plan = self.plan(base)
        if plan.state != PLAN_READY:
            if plan.state == PLAN_NO_OPERATOR:
                reason = tr("osiris_filter.tooltip_no_operator")
            elif plan.state == PLAN_NO_FOOTPRINT:
                reason = tr("osiris_filter.tooltip_no_footprint", operators=_SEP.join(plan.without_footprint))
            else:
                reason = tr("osiris_filter.unavailable")
            self._push(LEVEL_INFO, reason)
            return
        self._project().writeEntry(PROJECT_SCOPE, PROJECT_KEY, "1")
        report = apply_to_layers(self._osiris_layers(), self._context_for(base, plan.expression, True))
        self._watch(report, explicit=True)
        self._report(report, plan, plan.expression, explicit=True)

    def _disable(self) -> None:
        self._project().writeEntry(PROJECT_SCOPE, PROJECT_KEY, "0")
        base = self._base_info()
        report = apply_to_layers(self._osiris_layers(), self._context_for(base, None, True))
        self._watch(report, explicit=True)
        self._report(report, FilterPlan(PLAN_UNAVAILABLE), None, explicit=True)

    # -- reapplication -----------------------------------------------------------------

    def _implicit_wanted(self, base: Optional[BaseInfo]):
        plan = self.plan(base)
        wanted = plan.expression if plan.state == PLAN_READY and self.enabled() else None
        return plan, wanted

    def sync(self) -> Optional[ApplyReport]:
        """Passage implicite (ouverture, connexion, reconnexion, chargement) :
        reparation, pose ou elargissement si la bascule est active ; jamais de
        retrait pour une raison d'emprise (regle B). Hors projet Bridge ou
        hors connexion Bridge : aucune couche touchee. Rend le rapport, None
        si rien n'a ete fait. Un clic passe par on_toggled."""
        try:
            if not self._is_bridge_project():
                return None
            base = self._base_info()
            if base is None:
                return None
            plan, wanted = self._implicit_wanted(base)
            report = apply_to_layers(self._osiris_layers(), self._context_for(base, wanted, False))
            self._watch(report, explicit=False)
            self._report(report, plan, wanted, explicit=False)
            self._flush_repaired()   # avec ceux des layersAdded de la lecture
            return report
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : reapplication impossible ({exc})")
            return None
        finally:
            self.refresh_action()

    def on_layers_added(self, layers: Iterable) -> None:
        """Couche OSIRIS ajoutee apres coup (navigateur, chargement) : meme
        passage implicite que ``sync``, limite aux couches ajoutees."""
        try:
            added = [ly for ly in layers if is_osiris_filter_layer(ly)]
            if not added or not self._is_bridge_project():
                return
            base = self._base_info()
            if base is None:
                return
            plan, wanted = self._implicit_wanted(base)
            report = apply_to_layers(added, self._context_for(base, wanted, False))
            self._watch(report, explicit=False)
            self._report(report, plan, wanted, explicit=False)
            self.refresh_action()
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : couches ajoutees non traitees ({exc})")

    # -- couches en edition (regle E) ---------------------------------------------------

    def _watch(self, report: ApplyReport, explicit: bool) -> None:
        for layer in report.editing_layers:
            signal = getattr(layer, "editingStopped", None)
            if signal is None:
                continue
            try:
                layer_id = layer.id()
            except Exception:  # noqa: BLE001
                continue
            previous = self._watched.get(layer_id)
            if previous is not None:
                if previous[0] is layer:
                    # Un clic l'emporte sur un passage implicite deja en attente.
                    if explicit and not previous[2]:
                        self._watched[layer_id] = (layer, previous[1], True)
                    continue
                # Meme identifiant, autre objet (projet rouvert) : l'ancienne
                # attente ne se declenchera jamais, on la remplace.
                del self._watched[layer_id]
                _disconnect(previous[0], previous[1])

            def slot(*_args, _id=layer_id, _layer=layer):
                self._on_editing_stopped(_id, _layer)

            try:
                signal.connect(slot)
            except Exception:  # noqa: BLE001
                continue
            self._watched[layer_id] = (layer, slot, explicit)

    def _on_editing_stopped(self, layer_id: str, emitter=None) -> None:
        """Fin d'edition d'une couche sautee : debranchement (usage unique)
        puis ajustement selon l'etat COURANT de la bascule. Une attente qui
        ne porte pas sur l'objet emetteur est ignoree."""
        entry = self._watched.get(layer_id)
        if entry is None or (emitter is not None and entry[0] is not emitter):
            return
        del self._watched[layer_id]
        layer, slot, explicit = entry
        _disconnect(layer, slot)
        try:
            base = self._base_info()
            if explicit:
                if self.enabled():
                    plan = self.plan(base)
                    wanted = plan.expression if plan.state == PLAN_READY else None
                    if wanted is None:
                        return
                else:
                    wanted = None
            else:
                if base is None:
                    return
                _plan, wanted = self._implicit_wanted(base)
            report = apply_to_layers([layer], self._context_for(base, wanted, explicit))
            self._watch(report, explicit)
            self._log(f"Filtre OSIRIS : fin d'edition de {layer.name()} -> {sorted(report.by_outcome)}")
            self._log_kept(report)
            self._note_repaired(report.names(REPAIRED))
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : ajustement apres edition impossible ({exc})")
        finally:
            self.refresh_action()

    # -- messages (regle C) ------------------------------------------------------------

    def _report(self, report: ApplyReport, plan: FilterPlan, wanted: Optional[str], explicit: bool) -> None:
        applied, removed, repaired = report.count(APPLIED), report.count(REMOVED), report.count(REPAIRED)
        if applied or removed or repaired:
            self._log(f"Filtre OSIRIS : {applied} couche(s) filtree(s), {removed} rendue(s) entiere(s), "
                      f"{repaired} reparee(s) ({wanted or 'sans filtre'})")
        parts, level = [], LEVEL_INFO
        if explicit:
            if wanted is not None:
                filtered = report.count(APPLIED, ALREADY)
                operators = _SEP.join(plan.with_footprint)
                parts.append(tr("osiris_filter.enabled", operators=operators, count=filtered) if filtered
                             else tr("osiris_filter.enabled_none", operators=operators))
                if plan.without_footprint:
                    parts.append(tr("osiris_filter.without_footprint", operators=_SEP.join(plan.without_footprint)))
            else:
                parts.append(tr("osiris_filter.disabled", count=removed + repaired))
            level = LEVEL_SUCCESS
        notes = []
        if wanted is not None and report.names(USER_FILTER):
            notes.append(tr("osiris_filter.user_filter", names=_SEP.join(report.names(USER_FILTER))))
        if wanted is not None and report.names(NO_COLUMN):
            notes.append(tr("osiris_filter.no_column", names=_SEP.join(report.names(NO_COLUMN))))
        if report.names(EDITING):
            notes.append(tr("osiris_filter.editing", names=_SEP.join(report.names(EDITING))))
        if report.names(REFUSED):
            notes.append(tr("osiris_filter.refused", names=_SEP.join(report.names(REFUSED))))
        if explicit:
            parts.extend(notes)
            if report.names(EDITING) or report.names(REFUSED):
                level = LEVEL_WARNING
        else:
            for note in notes:
                self._log(note)     # implicite : journal seulement
            self._note_repaired(report.names(REPAIRED))   # un message par lecture (N2)
        self._log_kept(report)
        if not parts:
            return
        text = " ".join(parts)
        self._log(text)
        self._push(level, text)


    def _log_kept(self, report: ApplyReport) -> None:
        """Filtres gardes par un passage implicite (regle B) : journal seulement."""
        for name, old, new in report.kept:
            self._log(f"Filtre OSIRIS : filtre garde sur {name} (codes poses {_codes_text(old)}, "
                      f"codes voulus {_codes_text(new)}) ; reduction ou retrait sur clic seulement")

    # -- avertissement de reparation, regroupe (N2) -------------------------------------

    def _note_repaired(self, names) -> None:
        """Couches reparees a citer : regroupees jusqu'au prochain passage
        complet (sync) ou au rappel differe, pour qu'une lecture de projet
        (layersAdded couche par couche) ne donne qu'un avertissement."""
        fresh = [n for n in names if n not in self._pending_repaired]
        if not fresh:
            return
        self._pending_repaired.extend(fresh)
        if self._defer is None:
            self._flush_repaired()
            return
        if self._flush_scheduled:
            return
        self._flush_scheduled = True
        try:
            self._defer(self._flush_repaired)
        except Exception as exc:  # noqa: BLE001 -- pas de minuterie : tout de suite
            self._log(f"Filtre OSIRIS : avertissement non differe ({exc})")
            self._flush_repaired()

    def _flush_repaired(self) -> None:
        self._flush_scheduled = False
        names, self._pending_repaired = self._pending_repaired, []
        if not names:
            return
        try:
            text = tr("osiris_filter.repaired", names=_SEP.join(names))
            self._log(text)
            self._push(LEVEL_WARNING, text)
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : avertissement de reparation impossible ({exc})")


def _codes_text(codes) -> str:
    return ", ".join(codes) if codes else "?"


def _disconnect(layer, slot) -> None:
    try:
        layer.editingStopped.disconnect(slot)
    except Exception:  # noqa: BLE001 -- couche detruite, deja debranche
        pass


def create_toggle_action(controller: OsirisFilterController, parent, icon=None):
    """Cree la QAction a cocher et la lie a *controller* (masquee tant que
    rien ne la rend utile). ``triggered`` seulement : un setChecked du
    programme n'est jamais pris pour un clic. L'appelant la place dans ses
    menus (``controller.bind_menu`` pour les infobulles du menu du bouton)."""
    from qgis.PyQt.QtWidgets import QAction

    text = tr("osiris_filter.action")
    action = QAction(icon, text, parent) if icon is not None else QAction(text, parent)
    action.setCheckable(True)
    action.triggered.connect(lambda checked=False: controller.on_toggled(bool(checked)))
    controller.bind_action(action)
    return action


def install_toggle_action(controller: OsirisFilterController, menu, parent, icon=None):
    """create_toggle_action puis ajout a *menu* (infobulles du menu suivant la
    visibilite de la bascule)."""
    action = create_toggle_action(controller, parent, icon)
    menu.addAction(action)
    controller.bind_menu(menu)
    return action
