"""Bridge 2.5 : bascule « Filtrer OSIRIS sur l'emprise du projet ».

Relie la logique pure de bridge_osiris_filter au projet QGIS courant, a
l'action du menu et a la barre de messages. Aucune creation de widget ici :
l'action (QAction a cocher) est fournie par bridge_plugin, ce qui garde ce
module testable avec des doublures et sous vrai Qt (smoke_real_qt).

Jamais bloquant : chaque point d'entree attrape et journalise.
"""
from __future__ import annotations

from typing import Callable, Iterable, Mapping, Optional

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
    USER_FILTER,
    ApplyReport,
    FilterPlan,
    FootprintStatus,
    apply_to_layers,
    parse_enabled,
    plan_for,
)
from .i18n import tr

LEVEL_INFO = "info"
LEVEL_WARNING = "warning"
LEVEL_SUCCESS = "success"
_SEP = ", "


class OsirisFilterController:
    """*project_getter* : projet QGIS courant ; *statuses_getter* : statuts
    d'emprise lus a la connexion ({schema: FootprintStatus}) ou None (vue
    indisponible, hors connexion) ; *push(level, text)* : barre de messages ;
    *log(text)* : journal."""

    def __init__(self, project_getter: Callable, statuses_getter: Callable[[], Optional[Mapping[str, FootprintStatus]]],
                 push: Callable[[str, str], None], log: Callable[[str], None]):
        self._project = project_getter
        self._statuses = statuses_getter
        self._push = push
        self._log = log
        self._action = None
        self._updating = False

    # -- etat --------------------------------------------------------------------------

    def bind_action(self, action) -> None:
        self._action = action
        self.refresh_action()

    def unbind_action(self) -> None:
        self._action = None

    def enabled(self) -> bool:
        """Etat memorise dans le projet (desactive par defaut, decision 1)."""
        raw, _found = self._project().readEntry(PROJECT_SCOPE, PROJECT_KEY, "")
        return parse_enabled(raw)

    def plan(self) -> FilterPlan:
        project = self._project()
        operators = parse_project_operators(project.readEntry("bridge", "operator", "")[0])
        labels = parse_operator_labels(project.readEntry("bridge", "operator_labels", "")[0])
        return plan_for(operators, self._statuses(), labels)

    def _wanted(self, plan: FilterPlan) -> Optional[str]:
        return plan.expression if plan.state == PLAN_READY and self.enabled() else None

    # -- action ------------------------------------------------------------------------

    def refresh_action(self) -> None:
        """Visible seulement si la vue d'emprise est lisible ; active si au
        moins un operateur du projet a une emprise ; libelle et infobulle
        disent pourquoi elle est grisee."""
        action = self._action
        if action is None:
            return
        try:
            plan = self.plan()
            checked = plan.state == PLAN_READY and self.enabled()
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : etat illisible ({exc})")
            plan, checked = FilterPlan(PLAN_UNAVAILABLE), False
        self._updating = True
        try:
            action.setVisible(plan.state != PLAN_UNAVAILABLE)
            action.setEnabled(plan.state == PLAN_READY)
            action.setChecked(checked)
            if plan.state == PLAN_NO_OPERATOR:
                action.setText(tr("osiris_filter.action_no_operator"))
                action.setToolTip(tr("osiris_filter.tooltip_no_operator"))
            elif plan.state == PLAN_NO_FOOTPRINT:
                names = _SEP.join(plan.without_footprint)
                action.setText(tr("osiris_filter.action_no_footprint", operators=names))
                action.setToolTip(tr("osiris_filter.tooltip_no_footprint", operators=names))
            else:
                action.setText(tr("osiris_filter.action"))
                action.setToolTip(tr("osiris_filter.tooltip", operators=_SEP.join(plan.with_footprint) or "-"))
        finally:
            self._updating = False

    def on_toggled(self, checked) -> None:
        """Clic sur la bascule : etat ecrit dans le projet, filtre pose ou
        retire, resume dans la barre de messages."""
        if self._updating:
            return  # setChecked de refresh_action, pas un clic
        try:
            plan = self.plan()
            if plan.state != PLAN_READY:
                self.refresh_action()
                return
            self._project().writeEntry(PROJECT_SCOPE, PROJECT_KEY, "1" if checked else "0")
            self.sync(explicit=True)
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : bascule impossible ({exc})")
            self._push(LEVEL_WARNING, tr("osiris_filter.refused", names="-"))
            self.refresh_action()

    # -- reapplication -----------------------------------------------------------------

    def sync(self, explicit: bool = False) -> Optional[ApplyReport]:
        """Aligne toutes les couches OSIRIS du projet sur l'etat memorise et le
        plan courant (operateurs du projet, emprises lues). Vue indisponible :
        aucune couche touchee. Retourne le rapport, None si rien n'a ete fait."""
        try:
            plan = self.plan()
            if plan.state == PLAN_UNAVAILABLE:
                return None
            wanted = self._wanted(plan)
            report = apply_to_layers(self._project().mapLayers().values(), wanted)
            self._report(report, plan, wanted, explicit)
            return report
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : reapplication impossible ({exc})")
            return None
        finally:
            self.refresh_action()

    def on_layers_added(self, layers: Iterable) -> None:
        """Couche OSIRIS ajoutee apres coup (navigateur, chargement) : filtre
        POSE si la bascule est active, jamais retire ici (une ouverture de
        projet est realignee par ``sync``)."""
        try:
            plan = self.plan()
            wanted = self._wanted(plan)
            if wanted is None:
                return
            report = apply_to_layers(list(layers), wanted)
            if report.by_outcome:
                self._report(report, plan, wanted, explicit=False)
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Filtre OSIRIS : couches ajoutees non filtrees ({exc})")

    # -- messages ----------------------------------------------------------------------

    def _report(self, report: ApplyReport, plan: FilterPlan, wanted: Optional[str], explicit: bool) -> None:
        applied = report.count(APPLIED)
        removed = report.count(REMOVED)
        if applied or removed:
            self._log(f"Filtre OSIRIS : {applied} couche(s) filtree(s), {removed} rendue(s) entiere(s) "
                      f"({wanted or 'sans filtre'})")
        parts, level = [], LEVEL_INFO
        if explicit:
            if wanted is not None:
                filtered = report.count(APPLIED, ALREADY)
                operators = _SEP.join(plan.with_footprint)
                parts.append(tr("osiris_filter.enabled", operators=operators, count=filtered) if filtered
                             else tr("osiris_filter.enabled_none", operators=operators))
                if plan.without_footprint:
                    parts.append(tr("osiris_filter.without_footprint", operators=_SEP.join(plan.without_footprint)))
                level = LEVEL_SUCCESS
            else:
                parts.append(tr("osiris_filter.disabled", count=removed))
                level = LEVEL_SUCCESS
        if wanted is not None and report.names(USER_FILTER):
            parts.append(tr("osiris_filter.user_filter", names=_SEP.join(report.names(USER_FILTER))))
        if wanted is not None and report.names(NO_COLUMN):
            text = tr("osiris_filter.no_column", names=_SEP.join(report.names(NO_COLUMN)))
            if explicit:
                parts.append(text)
            else:
                self._log(text)
        if report.names(EDITING):
            parts.append(tr("osiris_filter.editing", names=_SEP.join(report.names(EDITING))))
            level = LEVEL_WARNING
        if report.names(REFUSED):
            parts.append(tr("osiris_filter.refused", names=_SEP.join(report.names(REFUSED))))
            level = LEVEL_WARNING
        if not parts:
            return
        text = " ".join(parts)
        self._log(text)
        self._push(level, text)


def install_toggle_action(controller: OsirisFilterController, menu, parent, icon=None):
    """Cree la QAction a cocher, l'ajoute a *menu* (infobulles visibles) et
    la lie a *controller* ; rend l'action (masquee tant que la vue d'emprise
    n'est pas lue). ``triggered`` seulement : un setChecked du programme
    n'est jamais pris pour un clic."""
    from qgis.PyQt.QtWidgets import QAction

    text = tr("osiris_filter.action")
    action = QAction(icon, text, parent) if icon is not None else QAction(text, parent)
    action.setCheckable(True)
    action.triggered.connect(lambda checked=False: controller.on_toggled(bool(checked)))
    menu.addAction(action)
    set_tips = getattr(menu, "setToolTipsVisible", None)
    if callable(set_tips):
        set_tips(True)
    controller.bind_action(action)
    return action
