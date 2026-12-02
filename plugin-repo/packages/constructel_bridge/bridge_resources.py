"""Contrôleur du panneau Ressources (lot 2) : fournisseur Processing
« Constructel », dock « Ressources Constructel », lecture du catalogue.

  * ``install`` (démarrage de QGIS) : lit l'index local, charge le fournisseur
    depuis la copie vérifiée et crée le dock caché. AUCUN accès réseau.
  * ``request_sync`` : lecture du catalogue dans une QgsTask (hors du fil de
    l'interface) à l'ouverture du dock (anti-rebond 60 s), à la connexion et
    sur ⟳ ; une seule lecture à la fois.
  * ``_on_sync_done`` (fil de l'interface) : fournisseur rafraîchi, PUIS purge
    des anciennes copies, puis rendu ; une erreur devient « hors connexion »,
    jamais une boîte.
  * ``set_identity`` : filtre ``projets=`` (dock ET fournisseur), sans réseau.
"""
from __future__ import annotations

import time
from datetime import datetime
from typing import Callable, Optional

from qgis.core import Qgis, QgsApplication, QgsProcessingModelAlgorithm
from qgis.PyQt.QtCore import Qt

from . import bridge_diagnostic
from .bridge_resources_catalog import (
    CATALOGUE_URL,
    catalogue_root,
    plan_loading,
    purge,
    read_index,
    sync_catalogue,
)
from .bridge_resources_dock import DockView, ResourceDetailsDialog, ResourcesDock
from .bridge_resources_model import build_groups, catalogue_rows, missing_algorithms, status
from .bridge_resources_provider import ConstructelProvider
from .i18n import tr

SHOWN_DEBOUNCE_S = 60.0
RESOURCE_SHARING_PLUGIN = "qgis_resource_sharing"

# Tâches en cours, gardées jusqu'à leur fin (le wrapper Python d'une QgsTask
# non référencée peut être collecté en plein travail) ; relâchées à la fin.
_PENDING_TASKS: list = []


def _release_task(task) -> None:
    for index, pending in enumerate(_PENDING_TASKS):
        if pending is task:
            del _PENDING_TASKS[index]
            return


def _qgs_task_runner(fn: Callable, on_finished: Callable):
    """QgsTask.fromFunction : *fn(task)* dans le gestionnaire de tâches,
    *on_finished(exception, result)* dans le fil de l'interface."""
    from qgis.core import QgsTask

    holder: dict = {}

    def finished(exception, result=None):
        _release_task(holder.get("task"))
        on_finished(exception, result)

    task = QgsTask.fromFunction(tr("res.status_syncing"), fn, on_finished=finished)
    holder["task"] = task
    _PENDING_TASKS.append(task)
    QgsApplication.taskManager().addTask(task)
    return task


def _resource_sharing_installed() -> bool:
    try:
        # lu à chaque appel : qgis.utils réaffecte la liste en relisant les extensions
        from qgis.utils import available_plugins

        return RESOURCE_SHARING_PLUGIN in available_plugins
    except Exception:  # noqa: BLE001 -- hors QGIS
        return False


def _qgis_version():
    try:
        return int(Qgis.QGIS_VERSION_INT)
    except Exception:  # noqa: BLE001 -- version illisible : aucune collection écartée
        return None


def _registry():
    return QgsApplication.processingRegistry()


def _registry_ids() -> frozenset:
    try:
        return frozenset(alg.id() for alg in _registry().algorithms())
    except Exception:  # noqa: BLE001 -- registre illisible : aucun doublon signalé
        return frozenset()


class ResourcesController:
    def __init__(self, iface, profile_dir: str, icon, log: Callable[[str], None],
                 clock: Callable[[], float] = time.monotonic, run_task: Optional[Callable] = None):
        self._iface = iface
        self._root = catalogue_root(profile_dir)
        self._icon = icon
        self._log = log
        self._clock = clock
        self._run_task = run_task or _qgs_task_runner
        self._index = None
        self._offline = False
        self._syncing = False
        self._sync_started = None
        self._task = None
        self._identity = None
        self._altered: dict = {}
        self._plan_key = None   # collections et versions chargées : rien à recharger si inchangé
        self._provider = None   # référence forte : QGIS plante si le fournisseur Python est collecté
        self._dock = None
        self._unloaded = False

    # -- cycle de vie --------------------------------------------------------------------

    def install(self):
        """Fournisseur depuis la copie locale, dock caché ; rend l'action
        d'affichage du dock. Aucun accès réseau."""
        self._index = read_index(self._root)
        self._dock = ResourcesDock(self._iface.mainWindow(), lambda: self.request_sync("refresh"),
                                   self.run, self.on_action)
        # QgisApp::addDockWidget affiche le dock : caché APRÈS l'ajout (QGIS
        # rétablit ensuite l'état mémorisé sous DOCK_OBJECT_NAME), puis seulement
        # branché sur visibilityChanged (pas de lecture à l'installation).
        self._iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._dock)
        self._dock.hide()
        self._dock.visibilityChanged.connect(self._on_visibility)
        provider = ConstructelProvider(self._icon)
        self._apply_plan(provider)
        if not _registry().addProvider(provider):
            raise RuntimeError("Processing provider 'constructel' already registered")
        self._provider = provider
        self._render()
        action = self._dock.toggleViewAction()
        icon = None
        try:
            icon = QgsApplication.getThemeIcon("/processingAlgorithm.svg")
        except Exception:  # noqa: BLE001 -- hors QGIS
            icon = None
        if icon is not None:
            action.setIcon(icon)
        action.setText(tr("menu.resources"))
        return action

    def unload(self) -> None:
        self._unloaded = True
        task, self._task = self._task, None
        if task is not None:
            try:
                task.cancel()
            except Exception:  # noqa: BLE001 -- tâche déjà terminée
                pass
        provider, self._provider = self._provider, None
        if provider is not None:
            try:
                _registry().removeProvider(provider)
            except Exception as exc:  # noqa: BLE001
                self._log(f"Ressources : fournisseur non retiré ({exc})")
        dock, self._dock = self._dock, None
        if dock is not None:
            try:
                self._iface.removeDockWidget(dock)
            except Exception as exc:  # noqa: BLE001
                self._log(f"Ressources : dock non retiré ({exc})")
            dock.deleteLater()

    # -- lecture du catalogue ------------------------------------------------------------

    def _on_visibility(self, visible) -> None:
        if visible:
            self.request_sync("shown")

    def request_sync(self, reason: str) -> bool:
        if self._unloaded or self._syncing:
            return False
        started = self._clock()
        if reason == "shown" and self._sync_started is not None and started - self._sync_started < SHOWN_DEBOUNCE_S:
            return False
        self._sync_started = started
        self._syncing = True
        self._render()
        root, previous = self._root, self._index
        now = datetime.now().astimezone().isoformat(timespec="seconds")

        def work(task=None):
            cancelled = (lambda: task.isCanceled()) if task is not None else (lambda: False)
            return sync_catalogue(root, CATALOGUE_URL, bridge_diagnostic.fetch_bytes, previous, now,
                                  is_cancelled=cancelled)

        holder = {"task": None, "done": False}

        def finished(exception, result=None):
            holder["done"] = True
            if self._task is holder["task"]:
                self._task = None
            self._on_sync_done(exception, result)

        task = self._run_task(work, finished)
        if not holder["done"]:
            holder["task"] = task
            self._task = task
        return True

    def _on_sync_done(self, exception, result) -> None:
        """Fil de l'interface : fournisseur rafraîchi, puis purge, puis rendu."""
        if self._unloaded:
            return
        self._syncing = False
        try:
            if exception is not None or result is None:
                detail = exception if exception is not None else "no result"
                self._log(f"Ressources : lecture du catalogue impossible ({detail})")
                self._offline = True
            elif result.error == "cancelled":
                pass
            else:
                self._offline = result.offline
                if result.offline:
                    self._log(f"Ressources : catalogue hors connexion ({result.error})")
                else:
                    self._index = result.index
                    self._reload_provider()
                    purge(self._root, result.keep)
        except Exception as exc:  # noqa: BLE001 -- jamais de boîte
            self._log(f"Ressources : mise à jour du catalogue interrompue ({exc})")
            self._offline = True
        self._render()

    # -- identité, fournisseur, rendu ----------------------------------------------------

    def set_identity(self, projet_codes) -> None:
        """Projets métier de la session (None : sans identité, tout est
        proposé) ; recharge le fournisseur sans réseau si le filtre change."""
        if projet_codes is not None:
            projet_codes = frozenset(projet_codes)
        self._identity = projet_codes
        self._reload_provider()
        self._render()

    def catalogue_algorithm_names(self) -> frozenset:
        """2.4 : noms des algorithmes du catalogue chargés (``constructel:<name>``) :
        un script de même nom dans la boîte à outils est un doublon Resource
        Sharing, jamais proposé à la publication."""
        loads = self._provider.load_report() if self._provider is not None else {}
        names = set()
        for load in loads.values():
            for algorithm_id in getattr(load, "algorithm_ids", ()) or ():
                names.add(str(algorithm_id).split(":", 1)[-1])
        return frozenset(names)

    def _apply_plan(self, provider) -> bool:
        """Plan du fournisseur ; rend vrai s'il diffère du plan chargé."""
        plan, altered = plan_loading(self._index, self._root, self._identity, _qgis_version())
        self._altered = altered
        key = tuple((c.entry.id, c.local_sha) for c in plan)
        changed = key != self._plan_key
        self._plan_key = key
        provider.set_plan(plan)
        return changed

    def _reload_provider(self) -> None:
        """Recharge le fournisseur seulement si les collections ou leurs
        versions changent : recharger réexécute chaque script et repeuple la
        boîte à outils."""
        if self._provider is None:
            return
        if self._apply_plan(self._provider):
            self._provider.refreshAlgorithms()

    def _render(self) -> None:
        if self._dock is None:
            return
        loads = self._provider.load_report() if self._provider is not None else {}
        catalogue = catalogue_rows(self._index, str(self._root), loads, self._altered, _registry_ids(),
                                   self._identity, _qgis_version())
        key, params = status(self._index, self._syncing, self._offline)
        view = DockView(tuple(build_groups([catalogue])), key, params, self._syncing,
                        _resource_sharing_installed())
        self._dock.render(view)

    # -- actions des lignes --------------------------------------------------------------

    def run(self, row, algorithm_id: str) -> None:
        bar = self._iface.messageBar()
        registry = _registry()
        algorithm = registry.algorithmById(algorithm_id)
        children = []
        if algorithm is None:
            children = [algorithm_id]
        elif isinstance(algorithm, QgsProcessingModelAlgorithm):
            children = [child.algorithmId() for child in algorithm.childAlgorithms().values()]
        missing = missing_algorithms(children, _registry_ids())
        if missing:
            bar.pushWarning("Constructel Bridge", tr("res.missing_algorithms", ids=", ".join(missing)))
            return
        try:
            import processing
        except ImportError:
            bar.pushWarning("Constructel Bridge", tr("res.processing_unavailable"))
            return
        processing.execAlgorithmDialog(algorithm_id)

    def on_action(self, key: str, row, group) -> None:
        """Actions du dock autres que ▶ (clés de ``row_actions`` /
        ``group_actions``)."""
        if key in ("view_code", "details") and row is not None:
            self.details(row)
            return
        self._log(f"Ressources : action {key} non disponible")

    def details(self, row) -> None:
        dialog = ResourceDetailsDialog(self._iface.mainWindow(), row)
        dialog.exec()
