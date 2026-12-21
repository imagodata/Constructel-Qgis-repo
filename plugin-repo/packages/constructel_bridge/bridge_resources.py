"""Contrôleur des ressources Constructel : fournisseur Processing
« Constructel », lecture du catalogue et des collections, menu du Bridge.

  * ``install`` (démarrage de QGIS) : lit l'index local, charge le fournisseur
    depuis la copie vérifiée et rend l'entrée de menu « Ressources
    Constructel ». AUCUN accès réseau.
  * ``request_sync`` : lecture du catalogue dans une QgsTask (hors du fil de
    l'interface) à la connexion et sur « Actualiser les ressources » ; une
    seule lecture à la fois.
  * ``_on_sync_done`` (fil de l'interface) : fournisseur rafraîchi, PUIS purge
    des anciennes copies, puis annonces ; une erreur devient « hors
    connexion », jamais une boîte.
  * ``set_identity`` : filtre ``projets=`` du fournisseur, sans réseau.

2.4 (lot 4) : ressources partagées des collections. ``request_sync`` relit
d'abord, dans le fil de l'interface, les collections (``CollectionsController
.refresh``) puis met à jour la copie locale partagée (seules les versions
changées sont récupérées) ; toute relecture réussie du contrôleur des
collections (après une écriture notamment) est suivie sans relire. Hors
connexion : dernier index vérifié, jamais celui d'un autre login. Un script
d'autrui n'est chargé qu'après acceptation de l'empreinte de SA version
(``accepted``, ``QgsSettings``).

2.4.2 : plus de dock (décision de Simon du 07/12 : il faisait doublon avec la
boîte à outils Processing, mêmes scripts et « Exécuter » des deux côtés).
Processing est le seul endroit où trouver et lancer les ressources, rangées
par collection (``group()`` du fournisseur). Ce que seul le dock offrait :

  * état de la lecture : première ligne (grisée) du sous-menu « Ressources
    Constructel » ; états des ressources (version conservée, indisponible,
    doublon) au journal « Constructel Bridge », chaque état une seule fois ;
  * ⟳ : « Actualiser les ressources » ;
  * scripts à approuver : annonce non bloquante dans la barre de messages
    (bouton « Examiner… ») après une lecture, et « Ressources à approuver… »
    dans le sous-menu ; mêmes dialogues de confiance qu'avant ;
  * visibilité élargie : annonce avec « Gérer les collections Bridge… », où
    « J'ai vu » et « Retirer » existent déjà ;
  * nouvelle collection, gestion, « Publier un fichier… » : sous-menu (et
    clic droit Processing, inchangé) ;
  * « Supprimer » une ressource : clic droit Processing « Supprimer de
    Bridge… » (bridge_toolbox_hooks).

« Voir le code » et « Détails » ne sont plus proposés hors du dialogue de
confiance (qui montre toujours le code complet avant tout import).

2.4.2, doublon chez l'auteur : une ressource dont je suis l'auteur et dont la
source liée (``links.json``) est dans un dossier de scripts (ou de modèles)
de Processing n'est pas chargée une seconde fois sous « Constructel ».
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from qgis.core import Qgis, QgsApplication, QgsSettings
from qgis.PyQt.QtWidgets import QMenu, QPushButton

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
from .bridge_resources_model import catalogue_rows, shared_groups, status
from .bridge_resources_publish import LinkStore
from .bridge_resources_shared import (
    TRUST_PREFIX,
    linked_in_processing,
    plan_shared,
    purge_shared,
    read_shared_index,
    shared_root,
    sync_shared,
)
from . import bridge_publication
from .bridge_resources_provider import ConstructelProvider
from .bridge_resources_trust import TrustDialog
from .i18n import tr

RESOURCE_SHARING_PLUGIN = "qgis_resource_sharing"
BAR_TITLE = "Constructel Bridge"
LOG_TAB = "Constructel Bridge"   # onglet du journal des messages (TAG de bridge_plugin)
MENU_KEYS = ("status", "refresh", "review", "new_collection", "manage", "publish_file", "log")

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


def _processing_folders() -> tuple:
    """(dossiers de scripts, dossiers de modèles) de Processing, ``()`` pour
    ce qui est illisible (Processing désactivé, hors QGIS)."""
    scripts, models = (), ()
    try:
        from processing.script.ScriptUtils import scriptsFolders

        scripts = tuple(str(folder) for folder in scriptsFolders() or () if folder)
    except Exception:  # noqa: BLE001
        scripts = ()
    try:
        from processing.modeler.ModelerUtils import ModelerUtils

        models = tuple(str(folder) for folder in ModelerUtils.modelsFolders() or () if folder)
    except Exception:  # noqa: BLE001
        models = ()
    return scripts, models


# -- textes (un appel tr littéral par clé) ---------------------------------------------------

def state_label(row) -> str:
    version = row.kept_version
    if row.state == "ok":
        return tr("res.state_ok")
    if row.state == "kept_previous":
        if row.reason == "hash":
            return tr("res.state_kept_hash", version=version)
        return tr("res.state_kept_download", version=version)
    if row.reason == "hash":
        return tr("res.state_unavailable_hash")
    if row.reason == "altered":
        return tr("res.state_unavailable_altered")
    if row.reason == "load_error":
        return tr("res.state_load_error")
    if row.reason == "qgis_version":
        return tr("res.state_qgis_version", version=row.required_qgis)
    if row.reason == "offline_missing":
        return tr("res.state_offline_missing")
    return tr("res.state_unavailable_download")


def duplicate_hint(name: str, rs_available: bool) -> str:
    """Explication du doublon ``script:<name>`` / ``constructel:<name>``."""
    if rs_available:
        return tr("res.duplicate_help_rs", name=name)
    return tr("res.duplicate_help_folder", name=name)


def status_text(key: str, params: dict) -> str:
    if key == "res.status_syncing":
        return tr("res.status_syncing")
    if key == "res.status_offline":
        return tr("res.status_offline", date=params.get("date", ""))
    if key == "res.status_read":
        return tr("res.status_read", date=params.get("date", ""))
    return tr("res.status_never")


def menu_label(key: str, pending: int = 0) -> str:
    if key == "refresh":
        return tr("res.menu_refresh")
    if key == "review":
        return tr("res.menu_review_count", count=pending) if pending else tr("res.menu_review")
    if key == "new_collection":
        return tr("menu.coll_new")
    if key == "manage":
        return tr("menu.coll_manage")
    if key == "publish_file":
        return tr("res.add_file")
    if key == "log":
        return tr("res.menu_log")
    return tr("res.status_never")


class ResourcesController:
    def __init__(self, iface, profile_dir: str, icon, log: Callable[[str], None],
                 clock: Callable[[], float] = time.monotonic, run_task: Optional[Callable] = None,
                 processing_folders: Optional[Callable[[], tuple]] = None):
        self._iface = iface
        self._root = catalogue_root(profile_dir)
        self._shared_root = shared_root(profile_dir)
        self._links_path = Path(str(profile_dir or "")) / "constructel_bridge" / "resources" / "links.json"
        self._icon = icon
        self._log = log
        self._clock = clock
        self._run_task = run_task or _qgs_task_runner
        self._processing_folders = processing_folders or _processing_folders
        self._index = None
        self._offline = False
        self._syncing = False
        self._sync_started = None
        self._task = None
        self._identity = None
        self._altered: dict = {}
        self._plan_key = None   # collections et versions chargées : rien à recharger si inchangé
        self._provider = None   # référence forte : QGIS plante si le fournisseur Python est collecté
        self._menu = None
        self._menu_actions: dict = {}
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
        self._skipped = frozenset()          # 2.4.2 : sources déjà chargées par Processing
        self._make_trust_dialog = TrustDialog   # injectable (tests)
        # 2.4.2 : annonces et journal, une fois par état
        self._announced_pending: set = set()
        self._announced_widened: set = set()
        self._logged_states: frozenset = frozenset()
        # messages de la barre encore affichés, par sorte (« pending », « widened ») :
        # une annonce remplace la précédente de même sorte, retirées au déchargement
        self._bar_items: dict = {}

    # -- cycle de vie --------------------------------------------------------------------

    def install(self):
        """Fournisseur depuis la copie locale ; rend l'action du sous-menu
        « Ressources Constructel ». Aucun accès réseau."""
        self._index = read_index(self._root)
        self._shared_index = read_shared_index(self._shared_root)
        provider = ConstructelProvider(self._icon)
        self._apply_plan(provider)
        if not _registry().addProvider(provider):
            raise RuntimeError("Processing provider 'constructel' already registered")
        self._provider = provider
        action = self._build_menu()
        self._update_menu()
        return action

    def _build_menu(self):
        parent = None
        try:
            parent = self._iface.mainWindow()
        except Exception:  # noqa: BLE001 -- hors QGIS
            parent = None
        menu = QMenu(tr("menu.resources"), parent)
        self._menu = menu
        self._menu_actions = {}
        for key in MENU_KEYS:
            if key in ("refresh", "new_collection", "log"):
                menu.addSeparator()
            text = status_text("res.status_never", {}) if key == "status" else menu_label(key)
            action = menu.addAction(text)
            if key == "status":
                action.setEnabled(False)
            else:
                action.triggered.connect(lambda *_args, k=key: self.on_menu(k))
            self._menu_actions[key] = action
        menu.aboutToShow.connect(self._update_menu)
        action = menu.menuAction()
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
        for kind in list(self._bar_items):
            self._retire(kind)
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
        menu, self._menu = self._menu, None
        self._menu_actions = {}
        if menu is not None:
            try:
                menu.deleteLater()
            except Exception:  # noqa: BLE001 -- doublure, QGIS en cours d'arrêt
                pass

    # -- menu ----------------------------------------------------------------------------

    def retranslate(self) -> None:
        """Changement de langue : titre et entrées du sous-menu (l'état et le
        compte « à approuver » suivent par ``_update_menu``)."""
        menu = self._menu
        if menu is None:
            return
        try:
            menu.setTitle(tr("menu.resources"))
            menu.menuAction().setText(tr("menu.resources"))
            for key, action in self._menu_actions.items():
                if key != "status":
                    action.setText(menu_label(key))
        except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers Qt
            self._log(f"Ressources : sous-menu non retraduit ({exc})")
        self._update_menu()

    def _collections_available(self) -> bool:
        if self._collections is None:
            return False
        try:
            return bool(self._collections.available())
        except Exception:  # noqa: BLE001
            return False

    def _collections_manageable(self) -> bool:
        """2.5.4 : « Gérer » ouvrable même publication suspendue (retrait)."""
        if self._collections is None:
            return False
        try:
            return bool(self._collections.can_manage())
        except Exception:  # noqa: BLE001
            return False

    def _status(self):
        shared_index = self._visible_shared_index()
        offline = self._offline or (self._shared_offline and shared_index is not None)
        return status(self._index or shared_index, self._syncing, offline)

    def _update_menu(self) -> None:
        """Libellés et états du sous-menu (à son ouverture et après chaque
        changement) ; aucune lecture réseau ni base."""
        actions = self._menu_actions
        if not actions:
            return
        try:
            key, params = self._status()
            actions["status"].setText(status_text(key, params))
            actions["refresh"].setEnabled(not self._syncing)
            pending = len(self.pending_rows())
            actions["review"].setText(menu_label("review", pending))
            actions["review"].setEnabled(pending > 0)
            available = self._collections_available()
            suspended = bridge_publication.publication_suspended()
            for name in ("new_collection", "publish_file"):
                # 2.5.4 : publication suspendue -> entrées masquées
                actions[name].setVisible(not suspended)
                actions[name].setEnabled(available and not suspended)
            actions["manage"].setEnabled(self._collections_manageable())
        except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers Qt
            self._log(f"Ressources : menu non mis à jour ({exc})")

    def on_menu(self, key: str) -> None:
        """Entrées du sous-menu « Ressources Constructel »."""
        try:
            if key == "refresh":
                self.request_sync("refresh")
            elif key == "review":
                self.review_pending()
            elif key == "log":
                self._open_log()
            elif key in ("new_collection", "manage", "publish_file"):
                controller = self._collections
                if controller is None:
                    self._log(f"Ressources : {key} indisponible (collections absentes)")
                elif key == "new_collection":
                    controller.new_collection(None)
                elif key == "manage":
                    controller.manage(None)
                else:
                    controller.publish_file()
        except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers Qt
            self._log(f"Ressources : entrée {key} en échec ({exc})")

    def _open_log(self) -> None:
        """Panneau des journaux, sur l'onglet « Constructel Bridge » quand
        ``openMessageLog`` accepte un nom d'onglet ; sinon sans argument
        (l'onglet affiché est alors celui que QGIS choisit)."""
        try:
            self._iface.openMessageLog(LOG_TAB)
        except TypeError:   # QGIS sans paramètre tabName (sip : arguments inattendus)
            self._iface.openMessageLog()

    # -- lecture du catalogue ------------------------------------------------------------

    def request_sync(self, reason: str) -> bool:
        if self._unloaded or self._syncing:
            return False
        self._sync_started = self._clock()
        self._syncing = True
        started = False
        try:
            started = self._start_sync()
        except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers l'appelant (menu, connexion)
            self._log(f"Ressources : lecture du catalogue non lancée ({exc})")
        finally:
            if not started:
                # lancement en échec : la lecture n'est pas restée « en cours »
                self._syncing = False
                self._task = None
                self._update_menu()
        return started

    def _start_sync(self) -> bool:
        """Relecture des collections puis tâche du catalogue (``request_sync``)."""
        self._sync_collections()
        self._update_menu()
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
        """Fil de l'interface : fournisseur rafraîchi, puis purge, puis annonces."""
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
        self._changed(announce=True)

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
        self._changed()

    def _current_login(self) -> str:
        try:
            return str(self._login() or "")
        except Exception:  # noqa: BLE001
            return ""

    def _visible_shared_index(self):
        """Index partagé utilisé : jamais celui d'un autre login (profil QGIS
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
                # 2.5.4 : lisible (et non « publiable ») : la publication peut être suspendue
                self._shared_offline = bool(controller.readable())
            except Exception:  # noqa: BLE001
                self._shared_offline = False
            return
        self._apply_snapshot(snapshot)

    def _on_collections_changed(self, controller) -> None:
        """Auditeur du contrôleur des collections (relecture réussie, après une
        écriture notamment) : la copie locale suit l'instantané, sans relire."""
        if self._unloaded or controller is not self._collections:
            return
        snapshot = getattr(controller, "snapshot", None)
        if snapshot is not None:
            self._apply_snapshot(snapshot)
            self._changed(announce=not self._syncing)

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

    # -- identité, fournisseur -----------------------------------------------------------

    def set_identity(self, projet_codes) -> None:
        """Projets métier de la session (None : sans identité, tout est
        proposé) ; recharge le fournisseur sans réseau si le filtre change."""
        if projet_codes is not None:
            projet_codes = frozenset(projet_codes)
        self._identity = projet_codes
        self._reload_provider()
        self._changed()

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

    def _linked_path(self, resource_id: str) -> Optional[str]:
        """Source liée sur ce poste (``links.json``, relu à chaque plan : le
        contrôleur des collections l'écrit à chaque publication)."""
        return LinkStore(self._links_path).path_of(resource_id)

    def _skip_linked(self, index) -> frozenset:
        """2.4.2 : mes ressources dont la source liée est déjà chargée par
        Processing (``linked_in_processing``) ; rien écarté en cas d'erreur."""
        if index is None:
            return frozenset()
        try:
            scripts, models = self._processing_folders()
            return linked_in_processing(index, self._linked_path, scripts, models)
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            self._log(f"Ressources : sources liées illisibles ({exc})")
            return frozenset()

    def _apply_plan(self, provider) -> bool:
        """Plan du fournisseur ; rend vrai s'il diffère du plan chargé."""
        plan, altered = plan_loading(self._index, self._root, self._identity, _qgis_version())
        self._altered = altered
        shared_index = self._visible_shared_index()
        skipped = self._skip_linked(shared_index)
        if skipped != self._skipped and skipped:
            self._log("Ressources : source liée déjà dans Processing, copie Constructel non chargée : "
                      + ", ".join(sorted(skipped)))
        self._skipped = skipped
        shared, pending, shared_altered = plan_shared(shared_index, self._shared_root, self.accepted, skip=skipped)
        self._pending, self._shared_altered = pending, shared_altered
        key = (tuple((c.entry.id, c.local_sha) for c in plan),
               tuple((item.entry.row.id, item.entry.local_sha, item.group_id, item.group_name) for item in shared))
        changed = key != self._plan_key
        self._plan_key = key
        provider.set_plan(plan)
        provider.set_shared_plan(shared)
        return changed

    def _reload_provider(self) -> None:
        """Recharge le fournisseur seulement si les collections, leurs
        versions ou leur rangement changent : recharger réexécute chaque script
        et repeuple la boîte à outils."""
        if self._provider is None:
            return
        if self._apply_plan(self._provider):
            self._provider.refreshAlgorithms()

    # -- état, annonces, journal ---------------------------------------------------------

    def _rows(self) -> list:
        """Lignes du catalogue puis des ressources partagées (une par
        ressource, collections confondues)."""
        loads = self._provider.load_report() if self._provider is not None else {}
        rows = list(catalogue_rows(self._index, str(self._root), loads, self._altered, _registry_ids(),
                                   self._identity, _qgis_version()).rows)
        shared_index = self._visible_shared_index()
        groups = shared_groups(shared_index, loads, self._pending, self._shared_altered, str(self._shared_root))
        seen = set()
        for group in groups:
            for row in group.rows:
                if row.resource_id in self._skipped or (row.key, row.collection_id) in seen:
                    continue
                seen.add((row.key, row.collection_id))
                rows.append(row)
        return rows

    def pending_rows(self) -> list:
        """Scripts d'autrui à approuver (une ligne par ressource, triées par nom)."""
        if not self._pending:
            return []
        rows, seen = [], set()
        for row in self._rows():
            if getattr(row, "trust", "") == "pending" and row.resource_id not in seen:
                seen.add(row.resource_id)
                rows.append(row)
        rows.sort(key=lambda r: (r.name.casefold(), r.resource_id))
        return rows

    def _changed(self, announce: bool = False) -> None:
        """Après tout changement : menu ; après une lecture (*announce*) :
        annonces dans la barre de messages et états au journal."""
        self._update_menu()
        if self._unloaded or not (announce or self._bar_items):
            return
        try:
            rows = self._rows()
            if announce:
                self._announce(rows)
                self._log_states(rows)
            else:
                self._retire_stale(rows)
        except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers Qt
            self._log(f"Ressources : annonces en échec ({exc})")

    def _announce(self, rows) -> None:
        """Une annonce par NOUVEL état : version à approuver (ressource,
        empreinte), visibilité élargie (collection, ressource). Une annonce
        remplace la précédente de même sorte ; un message dont l'objet a
        disparu est retiré. Un état n'est tenu pour annoncé que si le message
        a été affiché (barre indisponible, gestion absente : retenté à la
        lecture suivante)."""
        self._retire_stale(rows)
        pending = {(r.resource_id, r.sha256) for r in rows if getattr(r, "trust", "") == "pending"}
        fresh = pending - self._announced_pending
        self._announced_pending &= pending
        if fresh:
            count = len({rid for rid, _sha in pending})
            if self._push_with_button("pending", tr("res.pending_notice", count=count), tr("res.review_button"),
                                      self.review_pending):
                self._announced_pending = pending
        widened = {(r.collection_id, r.resource_id) for r in rows if getattr(r, "widened", False)}
        fresh_widened = widened - self._announced_widened
        self._announced_widened &= widened
        if fresh_widened and self._collections is not None:
            first = sorted(fresh_widened)[0][0]
            controller = self._collections
            if self._push_with_button("widened", tr("res.widened_notice", count=len({rid for _c, rid in widened})),
                                      tr("menu.coll_manage"), lambda: controller.manage(first)):
                self._announced_widened = widened

    def _log_states(self, rows) -> None:
        """États à signaler (version conservée, indisponible, doublon), chacun
        une seule fois tant qu'il dure."""
        rs_available = None
        lines = set()
        for row in rows:
            if row.state in ("ok", "pending") and not row.duplicate_of:
                continue
            text = f"Ressources : {row.name} : {state_label(row)}"
            for twin in row.duplicate_of:
                if rs_available is None:
                    rs_available = _resource_sharing_installed()
                text += " — " + duplicate_hint(twin.partition(":")[2], rs_available)
            lines.add(text)
        for line in sorted(lines - self._logged_states):
            self._log(line)
        self._logged_states = frozenset(lines)

    def _retire_stale(self, rows) -> None:
        """Retire le message dont l'objet a disparu (plus rien à approuver,
        plus de visibilité élargie)."""
        if "pending" in self._bar_items and not any(getattr(r, "trust", "") == "pending" for r in rows):
            self._retire("pending")
        if "widened" in self._bar_items and not any(getattr(r, "widened", False) for r in rows):
            self._retire("widened")

    def _retire(self, kind: str) -> None:
        """Retire le message *kind* de la barre ; déjà fermé par l'utilisateur
        (objet C++ détruit : RuntimeError de sip) ou barre disparue : rien."""
        entry = self._bar_items.pop(kind, None)
        if entry is None:
            return
        bar, item = entry
        try:
            bar.popWidget(item)
        except Exception:  # noqa: BLE001 -- message déjà fermé, QGIS en cours d'arrêt
            pass

    def _push_with_button(self, kind: str, text: str, button_text: str, callback: Callable) -> bool:
        """Message non bloquant avec un bouton (barre de messages de QGIS), à
        la place du précédent de même *kind* ; sans ``createMessage`` :
        message simple. Rend True si un message a été affiché."""
        try:
            bar = self._iface.messageBar()
        except Exception as exc:  # noqa: BLE001
            self._log(f"Ressources : message non affiché ({exc}) : {text}")
            return False
        self._retire(kind)
        try:
            item = bar.createMessage(BAR_TITLE, text)
            button = QPushButton(button_text)

            def clicked(*_args):
                if self._bar_items.get(kind, (None, None))[1] is item:
                    self._retire(kind)
                else:
                    try:
                        bar.popWidget(item)
                    except Exception:  # noqa: BLE001 -- message déjà fermé
                        pass
                try:
                    callback()
                except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers Qt
                    self._log(f"Ressources : « {button_text} » en échec ({exc})")

            button.clicked.connect(clicked)
            item.layout().addWidget(button)
            bar.pushWidget(item, Qgis.MessageLevel.Info, 0)
            self._bar_items[kind] = (bar, item)
            return True
        except Exception:  # noqa: BLE001 -- barre sans createMessage (doublure, version)
            try:
                bar.pushInfo(BAR_TITLE, text)
                return True
            except Exception as exc:  # noqa: BLE001
                self._log(f"Ressources : message non affiché ({exc}) : {text}")
                return False

    # -- confiance -----------------------------------------------------------------------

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
            self._iface.messageBar().pushWarning(BAR_TITLE, tr("res.trust_version_changed"))
            return None
        QgsSettings().setValue(TRUST_PREFIX + row.resource_id, entry.local_sha)
        return row.resource_id

    def review_pending(self) -> int:
        """« Ressources à approuver… » : un dialogue de confiance par script
        d'autrui en attente (« Annuler » passe au suivant) ; fournisseur
        rechargé ensuite. Rend le nombre de ressources chargées."""
        rows = self.pending_rows()
        bar = self._iface.messageBar()
        if not rows:
            self._retire("pending")
            bar.pushInfo(BAR_TITLE, tr("res.review_none"))
            return 0
        accepted = [rid for rid in (self._confirm_trust(row) for row in rows) if rid]
        if not accepted:
            self._update_menu()
            return 0
        self._reload_provider()
        loads = self._provider.load_report() if self._provider is not None else {}
        loaded = [rid for rid in accepted
                  if getattr(loads.get(f"shared:{rid}"), "algorithm_ids", ())]
        self._announced_pending = {key for key in self._announced_pending if key[0] not in accepted}
        if loaded:
            bar.pushSuccess(BAR_TITLE, tr("res.review_done", count=len(loaded)))
        if len(loaded) < len(accepted):
            bar.pushWarning(BAR_TITLE, tr("res.state_load_error"))
        if not self.pending_rows():
            self._retire("pending")       # objet du message traité par le menu ou le bouton
        self._update_menu()
        return len(loaded)

    def _shared_context(self, row):
        """(entrée de l'index, noms des collections) d'une ligne partagée."""
        index = self._visible_shared_index()
        if index is None or getattr(row, "origin", "catalogue") != "shared":
            return None, []
        entry = next((e for e in index.entries if e.row.id == row.resource_id), None)
        names = {c.id: c.name for c in index.collections}
        collection_ids = entry.row.collection_ids if entry is not None else ()
        return entry, sorted({names[c] for c in collection_ids if c in names}, key=str.casefold)
