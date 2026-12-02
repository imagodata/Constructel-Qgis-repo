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

2.4 (lot 4) : ressources partagées des collections. ``request_sync`` relit
d'abord, dans le fil de l'interface, les collections (``CollectionsController
.refresh``) puis met à jour la copie locale partagée (seules les versions
changées sont récupérées) ; toute relecture réussie du contrôleur des
collections (après une écriture notamment) notifie le dock, qui suit sans
relire lui-même. Hors connexion : dernier index vérifié, jamais celui d'un
autre login. Un script d'autrui n'est chargé qu'après acceptation de
l'empreinte de SA version (``accepted``, ``QgsSettings``).
"""
from __future__ import annotations

import time
from datetime import datetime
from typing import Callable, Optional

from qgis.core import Qgis, QgsApplication, QgsProcessingModelAlgorithm, QgsSettings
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
from .bridge_collections_model import format_version_date
from .bridge_resources_dock import DockView, ResourceDetailsDialog, ResourcesDock, TrustDialog
from .bridge_resources_model import build_groups, catalogue_rows, missing_algorithms, shared_groups, status
from .bridge_resources_shared import (
    TRUST_PREFIX,
    plan_shared,
    purge_shared,
    read_shared_index,
    shared_root,
    sync_shared,
)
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
        self._shared_root = shared_root(profile_dir)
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
        # 2.4 : ressources partagées des collections
        self._collections = None
        self._fetch = None
        self._login: Callable[[], str] = lambda: ""
        self._shared_index = None
        self._shared_offline = False
        self._synced_snapshot = None
        self._pending = frozenset()
        self._shared_altered: dict = {}
        self._opened_qgis_project = None
        self._make_trust_dialog = TrustDialog   # injectable (tests)

    # -- cycle de vie --------------------------------------------------------------------

    def install(self):
        """Fournisseur depuis la copie locale, dock caché ; rend l'action
        d'affichage du dock. Aucun accès réseau."""
        self._index = read_index(self._root)
        self._shared_index = read_shared_index(self._shared_root)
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
        self._collections = None
        self._fetch = None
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
        self._sync_collections()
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

    # -- 2.4 : collections et ressources partagées ---------------------------------------

    def set_collections(self, controller, fetch: Optional[Callable], login: Optional[Callable[[], str]]) -> None:
        """Contrôleur des collections (None : base sans 629 ou extension
        rechargée), récupération d'un contenu ``fetch(id) -> FetchResult``,
        login de la session (``""`` hors connexion)."""
        self._collections = controller
        self._fetch = fetch
        self._login = login or (lambda: "")
        self._synced_snapshot = None
        if controller is not None:
            controller.add_listener(lambda c=controller: self._on_collections_changed(c))
        self._reload_provider()
        self._render()

    def _current_login(self) -> str:
        try:
            return str(self._login() or "")
        except Exception:  # noqa: BLE001
            return ""

    def _visible_shared_index(self):
        """Index partagé montré : jamais celui d'un autre login (profil QGIS
        partagé) ; hors connexion (login inconnu), le dernier index."""
        index = self._shared_index
        if index is None:
            return None
        login = self._current_login()
        if login and index.login and index.login.lower() != login.lower():
            return None
        return index

    def _sync_collections(self) -> None:
        """Fil de l'interface, AVANT la tâche du catalogue : relecture des
        collections ; ``None`` (login partagé, base sans 629, hors connexion)
        garde l'index précédent, sans boîte."""
        controller = self._collections
        if controller is None:
            return
        try:
            snapshot = controller.refresh()
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Ressources : collections illisibles ({exc})")
            snapshot = None
        if snapshot is None:
            try:
                self._shared_offline = bool(controller.available())
            except Exception:  # noqa: BLE001
                self._shared_offline = False
            return
        self._apply_snapshot(snapshot)

    def _on_collections_changed(self, controller) -> None:
        """Auditeur du contrôleur des collections (relecture réussie, après une
        écriture notamment) : le dock suit l'instantané, sans relire."""
        if self._unloaded or controller is not self._collections:
            return
        snapshot = getattr(controller, "snapshot", None)
        if snapshot is not None:
            self._apply_snapshot(snapshot)
            self._render()

    def _fetch_content(self, resource_id: str):
        fetch = self._fetch
        return fetch(resource_id) if fetch is not None else None

    def _apply_snapshot(self, snapshot) -> None:
        """Copie locale des seules versions changées, index, fournisseur,
        PUIS purge des copies qui ne sont plus listées."""
        if snapshot is self._synced_snapshot:
            return
        self._synced_snapshot = snapshot
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        try:
            result = sync_shared(self._shared_root, snapshot, self._fetch_content, self._visible_shared_index(), now,
                                 self._current_login())
        except Exception as exc:  # noqa: BLE001 -- jamais de boîte
            self._log(f"Ressources : copie des ressources partagées interrompue ({exc})")
            self._shared_offline = True
            return
        self._shared_index = result.index
        self._shared_offline = False
        self._reload_provider()
        purge_shared(self._shared_root, result.keep)

    def accepted(self, resource_id: str) -> Optional[str]:
        """Empreinte acceptée sur ce profil pour la ressource, ou None."""
        try:
            value = QgsSettings().value(TRUST_PREFIX + resource_id)
        except Exception:  # noqa: BLE001
            return None
        return str(value) if value else None

    def set_opened_qgis_project(self, name: Optional[str]) -> None:
        """Projet QGIS ouvert (sa collection rattachée remonte) : rendu seul."""
        if name == self._opened_qgis_project:
            return
        self._opened_qgis_project = name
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
        shared, pending, shared_altered = plan_shared(self._visible_shared_index(), self._shared_root, self.accepted)
        self._pending, self._shared_altered = pending, shared_altered
        key = (tuple((c.entry.id, c.local_sha) for c in plan),
               tuple((item.entry.row.id, item.entry.local_sha) for item in shared))
        changed = key != self._plan_key
        self._plan_key = key
        provider.set_plan(plan)
        provider.set_shared_plan(shared)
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
        shared_index = self._visible_shared_index()
        groups = [catalogue] + shared_groups(shared_index, loads, self._pending, self._shared_altered,
                                             self._opened_qgis_project, str(self._shared_root))
        offline = self._offline or (self._shared_offline and shared_index is not None)
        key, params = status(self._index or shared_index, self._syncing, offline)
        can_create = False
        if self._collections is not None:
            try:
                can_create = bool(self._collections.available())
            except Exception:  # noqa: BLE001
                can_create = False
        view = DockView(tuple(build_groups(groups)), key, params, self._syncing,
                        _resource_sharing_installed(), can_create)
        self._dock.render(view)

    # -- actions des lignes --------------------------------------------------------------

    def _confirm_trust(self, row) -> Optional[str]:
        """Dialogue de confiance d'une ligne « à approuver » ; rend l'identifiant
        de la ressource acceptée, ou None (refus, ou version changée depuis
        l'affichage de la ligne : rien n'est mémorisé)."""
        entry, names = self._shared_context(row)
        author = ""
        version_date = ""
        if entry is not None:
            author = entry.row.updated_by_display or entry.row.owner_display or entry.row.owner
            version_date = format_version_date(entry.row.updated_at)
        dialog = self._make_trust_dialog(self._iface.mainWindow(), row, author or row.owner_display,
                                         version_date, names)
        if not dialog.exec():
            return None
        entry, _names = self._shared_context(row)
        if entry is None or not entry.local_sha or entry.local_sha != row.sha256:
            self._iface.messageBar().pushWarning("Constructel Bridge", tr("res.trust_version_changed"))
            self._render()
            return None
        QgsSettings().setValue(TRUST_PREFIX + row.resource_id, entry.local_sha)
        return row.resource_id

    def run(self, row, algorithm_id: Optional[str]) -> None:
        bar = self._iface.messageBar()
        if getattr(row, "trust", "") == "pending":
            accepted = self._confirm_trust(row)
            if accepted is None:
                return
            self._reload_provider()
            self._render()
            load = self._provider.load_report().get(f"shared:{accepted}") if self._provider is not None else None
            ids = tuple(getattr(load, "algorithm_ids", ()) or ())
            if not ids:
                bar.pushWarning("Constructel Bridge", tr("res.state_load_error"))
                return
            algorithm_id = algorithm_id if algorithm_id in ids else ids[0]
        if not algorithm_id:
            return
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
        controller = self._collections
        if controller is None:
            self._log(f"Ressources : action {key} indisponible (collections absentes)")
            return
        rid = getattr(row, "resource_id", "") if row is not None else ""
        cid = getattr(group, "collection_id", "") if group is not None else ""
        try:
            if key == "update" and rid:
                controller.update_resource(rid)
            elif key == "add_to_collection" and rid:
                controller.add_existing(rid)
            elif key == "remove_from_collection" and rid and cid:
                controller.remove_item(cid, rid)
            elif key == "acknowledge" and rid and cid:
                controller.acknowledge(cid, rid)
            elif key == "delete_resource" and rid:
                controller.delete_resource(rid)
            elif key == "manage":
                controller.manage(cid or None)
            elif key == "new_collection":
                controller.new_collection(None)
            elif key == "add_file":
                controller.publish_file()
            else:
                self._log(f"Ressources : action {key} sans cible")
        except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers Qt
            self._log(f"Ressources : action {key} en échec ({exc})")

    def _shared_context(self, row):
        """(entrée de l'index, noms des collections) d'une ligne partagée."""
        index = self._visible_shared_index()
        if index is None or getattr(row, "origin", "catalogue") != "shared":
            return None, []
        entry = next((e for e in index.entries if e.row.id == row.resource_id), None)
        names = {c.id: c.name for c in index.collections}
        collection_ids = entry.row.collection_ids if entry is not None else ()
        return entry, sorted({names[c] for c in collection_ids if c in names}, key=str.casefold)

    def details(self, row) -> None:
        """Copie locale en lecture seule (jamais importée) ; pour une ressource
        partagée, ses collections et l'auteur de la version."""
        if getattr(row, "origin", "catalogue") == "shared":
            entry, names = self._shared_context(row)
            author = ""
            if entry is not None:
                author = entry.row.updated_by_display or entry.row.owner_display or entry.row.owner
            dialog = ResourceDetailsDialog(self._iface.mainWindow(), row, source=", ".join(names) or "—",
                                           author=author or row.owner_display)
        else:
            dialog = ResourceDetailsDialog(self._iface.mainWindow(), row)
        dialog.exec()
