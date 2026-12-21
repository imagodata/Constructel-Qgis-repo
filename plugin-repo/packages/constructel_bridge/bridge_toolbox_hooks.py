"""Menu contextuel de la boîte à outils Processing (Bridge 2.4, décision 20) :
« Ajouter à la collection Bridge… » / « Mettre à jour dans Bridge… »,
« Nouvelle collection Bridge… » (et « Gérer les collections Bridge… » quand la
gestion est branchée) sur les scripts et modèles de l'utilisateur.

Deux mécanismes, choisis par capacité, JAMAIS les deux :

* QGIS ≥ 4.4 : ``QgsGui.processingGuiRegistry().registerProviderToolboxContextAction``
  sous la clé propre ``constructel_bridge`` ; le retrait ne désenregistre que
  cette clé (désenregistrer ``script`` détruirait « Modifier le script… »).
* QGIS 3.28 à 4.2 : ``processing.gui.ProviderActions.ProviderContextMenuActions`` ;
  le retrait ne désenregistre que NOS objets.

À chaque ouverture du menu : aucune lecture de fichier, aucune requête
(``light_source``) ; la source complète (lecture, validation, modèle du projet
sérialisé) n'est construite qu'au déclenchement. Une exception ne casse jamais
le menu de QGIS : l'entrée est masquée et le détail va au journal.

2.4.2 (dock Ressources retiré) : « Supprimer de Bridge… » sur une ressource
que j'ai publiée, qu'elle soit vue par sa source (``script:`` / ``model:``)
ou par sa copie partagée (``constructel:r<uuid>_…``) ; « Gérer les
collections Bridge… » aussi sur une ressource partagée du fournisseur
Constructel, sa collection présélectionnée ; « Ajouter à une autre collection Bridge… » sur MA ressource
partagée (``add_existing`` : aucune nouvelle version, rien à réapprouver ;
le dock était son seul appelant). Résolution sur l'instantané en mémoire
(``handlers.owned`` / ``handlers.shared``), sans requête.
"""
from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass, field
from typing import Callable, Optional

from . import bridge_publication
from .bridge_resources_publish import PublishSource, read_limited, main_file_problem, source_from_file
from .i18n import tr

ACTION_KEY = "constructel_bridge"
SHARED_PROVIDER = "constructel"   # fournisseur des ressources partagées (bridge_resources_provider)
SPEC_ADD, SPEC_UPDATE, SPEC_NEW, SPEC_MANAGE = "add", "update", "new", "manage"
SPEC_DELETE, SPEC_ADD_EXISTING = "delete", "add_existing"
# ordre du menu : « Ajouter à une autre collection… » avant « Gérer » sur une ressource partagée
SPECS = (SPEC_ADD, SPEC_UPDATE, SPEC_NEW, SPEC_ADD_EXISTING, SPEC_MANAGE, SPEC_DELETE)


def active_specs() -> tuple:
    """2.5.4 : entrées posées ; publication suspendue (``bridge_publication``) :
    ni ajout, ni mise à jour, ni nouvelle collection (« Gérer » et « Supprimer » restent)."""
    return tuple(spec for spec in SPECS if bridge_publication.spec_allowed(spec))
_SAFE_NAME = re.compile(r"[^A-Za-z0-9_-]+")


def _ignore(_message: str) -> None:
    pass


@dataclass(frozen=True)
class ToolboxHandlers:
    eligible: Callable[[str, str, Optional[str]], bool]
    choice: Callable[[PublishSource], str]
    add: Callable[[PublishSource], object]
    update: Callable[[PublishSource], object]
    new: Callable[[Optional[PublishSource]], object]
    manage: Optional[Callable[[], object]] = None
    log: Callable[[str], None] = field(default=_ignore)
    error: Callable[[str], None] = field(default=_ignore)
    # 2.4.2 : ressource publiée par moi pour (fournisseur, algorithme, source
    # légère ou None), ressource partagée d'un algorithme ``constructel:``, suppression
    owned: Optional[Callable[[str, str, Optional[PublishSource]], Optional[str]]] = None
    shared: Optional[Callable[[str], Optional[str]]] = None
    delete: Optional[Callable[[str], object]] = None
    # 2.4.2 (revue) : ajout de MA ressource partagée à une autre collection, sans republier
    add_existing: Optional[Callable[[str], object]] = None
    # 2.4.2 (revue) : collection d'un algorithme ``constructel:`` (présélection de « Gérer »)
    shared_collection: Optional[Callable[[str], Optional[str]]] = None


def spec_label(spec: str) -> str:
    """Libellé d'une entrée (K11 : un appel tr littéral par clé)."""
    if spec == SPEC_ADD:
        return tr("menu.coll_add")
    if spec == SPEC_UPDATE:
        return tr("menu.coll_update")
    if spec == SPEC_NEW:
        return tr("menu.coll_new")
    if spec == SPEC_DELETE:
        return tr("menu.coll_delete")
    if spec == SPEC_ADD_EXISTING:
        return tr("menu.coll_add_other")
    return tr("menu.coll_manage")


def mechanism() -> Optional[str]:
    """« cpp » (QGIS ≥ 4.4), sinon « python » (3.28 à 4.2), sinon None."""
    try:
        from qgis import gui

        registry = gui.QgsGui.processingGuiRegistry()
        if (hasattr(registry, "registerProviderToolboxContextAction")
                and hasattr(gui, "QgsProcessingToolboxContextAction")):
            return "cpp"
    except Exception:  # noqa: BLE001 -- QGIS sans registre : mécanisme Python
        pass
    try:
        from processing.gui.ContextAction import ContextAction  # noqa: F401
        from processing.gui.ProviderActions import ProviderContextMenuActions  # noqa: F401
    except Exception:  # noqa: BLE001 -- Processing désactivé
        return None
    return "python"


# -- sources ------------------------------------------------------------------------------------

def _algorithm(provider_id: str, algorithm_name: str):
    from qgis.core import QgsApplication

    return QgsApplication.processingRegistry().algorithmById(f"{provider_id}:{algorithm_name}")


def _script_path(algorithm_name: str) -> Optional[str]:
    try:
        from processing.script.ScriptUtils import findAlgorithmSource

        return findAlgorithmSource(algorithm_name) or None
    except Exception:  # noqa: BLE001
        return None


def _model_path(algorithm) -> Optional[str]:
    try:
        return str(algorithm.sourceFilePath() or "") or None
    except Exception:  # noqa: BLE001 -- modèle du projet ou version sans sourceFilePath
        return None


def _display_name(algorithm, algorithm_name: str) -> str:
    try:
        return str(algorithm.displayName() or algorithm_name) if algorithm is not None else algorithm_name
    except Exception:  # noqa: BLE001
        return algorithm_name


def light_source(provider_id: str, algorithm_name: str, algorithm) -> Optional[PublishSource]:
    """Source sans lecture de fichier (appelée à chaque ouverture du menu)."""
    display = _display_name(algorithm, algorithm_name)
    if provider_id == "script":
        path = _script_path(algorithm_name)
        if not path:
            return None
        return PublishSource("script", display, path, None, provider_id, algorithm_name)
    if provider_id in ("model", "project"):
        path = _model_path(algorithm) if (algorithm is not None and provider_id == "model") else None
        return PublishSource("model", display, path, None, provider_id, algorithm_name)
    return None


def source_for(provider_id: str, algorithm_name: str, algorithm=None, tmp_dir: Optional[str] = None,
               log: Callable[[str], None] = _ignore) -> Optional[PublishSource]:
    """Source complète au déclenchement : fichier lu et validé (jamais
    importé) ; modèle sans fichier sérialisé par ``toFile``. None en échec."""
    try:
        if algorithm is None:
            algorithm = _algorithm(provider_id, algorithm_name)
        light = light_source(provider_id, algorithm_name, algorithm)
        if light is None:
            return None
        if light.path:
            # algorithme déjà chargé par QGIS : pas de nouvelle analyse ast
            source = source_from_file(light.path, require_algorithm=False)
            if source is None:
                return None
            return PublishSource(source.kind, light.display_name, source.path, None, provider_id, algorithm_name)
        if algorithm is None:
            return None
        safe = _SAFE_NAME.sub("_", algorithm_name) or "model"
        with tempfile.TemporaryDirectory(dir=tmp_dir) as folder:
            target = os.path.join(folder, f"{safe}.model3")
            if algorithm.toFile(target) is False:
                return None
            content = read_limited(target)
        if content is None or main_file_problem("model", content):
            return None
        return PublishSource("model", light.display_name, None, content, provider_id, algorithm_name)
    except Exception as exc:  # noqa: BLE001
        log(f"Collections : source de {provider_id}:{algorithm_name} illisible ({exc})")
        return None


# -- actions ------------------------------------------------------------------------------------

class _Logic:
    """Visibilité et déclenchement communs aux deux mécanismes."""

    def __init__(self, spec: str, handlers: ToolboxHandlers):
        self.spec = spec
        self.handlers = handlers

    def _owned(self, provider_id: str, algorithm_name: str, algorithm=None) -> Optional[str]:
        """Identifiant de MA ressource publiée pour cet algorithme, ou None."""
        handlers = self.handlers
        if handlers.owned is None:
            return None
        source = None
        if provider_id != SHARED_PROVIDER:
            if algorithm is None:
                algorithm = _algorithm(provider_id, algorithm_name)
            source = light_source(provider_id, algorithm_name, algorithm)
            if source is None:
                return None
        return handlers.owned(provider_id, algorithm_name, source) or None

    def visible(self, provider_id: str, algorithm_name: str, algorithm=None) -> bool:
        handlers = self.handlers
        try:
            if not bridge_publication.spec_allowed(self.spec):
                return False
            if self.spec == SPEC_MANAGE and handlers.manage is None:
                return False
            if self.spec == SPEC_DELETE:
                return handlers.delete is not None and self._owned(provider_id, algorithm_name, algorithm) is not None
            if self.spec == SPEC_ADD_EXISTING:
                return (provider_id == SHARED_PROVIDER and handlers.add_existing is not None
                        and self._owned(provider_id, algorithm_name, algorithm) is not None)
            if provider_id == SHARED_PROVIDER:
                return (self.spec == SPEC_MANAGE and handlers.shared is not None
                        and handlers.shared(algorithm_name) is not None)
            if algorithm is None:
                algorithm = _algorithm(provider_id, algorithm_name)
            source = light_source(provider_id, algorithm_name, algorithm)
            if source is None or not handlers.eligible(provider_id, algorithm_name, source.path):
                return False
            if self.spec in (SPEC_ADD, SPEC_UPDATE):
                return handlers.choice(source) == self.spec
            return True
        except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers le menu de QGIS
            handlers.log(f"Collections : entrée « {self.spec} » masquée ({exc})")
            return False

    def trigger(self, provider_id: str, algorithm_name: str, algorithm=None) -> None:
        handlers = self.handlers
        try:
            if not bridge_publication.spec_allowed(self.spec):
                handlers.error(tr("coll.publication_suspended"))
                return
            if self.spec == SPEC_MANAGE:
                if handlers.manage is None:
                    return
                collection_id = None
                if provider_id == SHARED_PROVIDER and handlers.shared_collection is not None:
                    collection_id = handlers.shared_collection(algorithm_name)
                if collection_id:
                    handlers.manage(collection_id)
                else:
                    handlers.manage()
                return
            if self.spec == SPEC_DELETE:
                resource_id = self._owned(provider_id, algorithm_name, algorithm)
                if resource_id is None or handlers.delete is None:
                    handlers.error(tr("coll.err_resource_not_found"))
                    return
                handlers.delete(resource_id)
                return
            if self.spec == SPEC_ADD_EXISTING:
                resource_id = self._owned(provider_id, algorithm_name, algorithm)
                if resource_id is None or handlers.add_existing is None:
                    handlers.error(tr("coll.err_resource_not_found"))
                    return
                handlers.add_existing(resource_id)
                return
            source = source_for(provider_id, algorithm_name, algorithm, log=handlers.log)
            if source is None:
                handlers.error(tr("coll.err_source_unreadable"))
                return
            if self.spec == SPEC_ADD:
                handlers.add(source)
            elif self.spec == SPEC_UPDATE:
                handlers.update(source)
            else:
                handlers.new(source)
        except Exception as exc:  # noqa: BLE001
            handlers.log(f"Collections : « {self.spec} » en échec sur {provider_id}:{algorithm_name} ({exc})")
            handlers.error(tr("coll.err_unexpected"))


def _cpp_action(logic: _Logic):
    from qgis.gui import QgsProcessingToolboxContextAction

    class BridgeToolboxAction(QgsProcessingToolboxContextAction):
        def __init__(self, label, inner):
            super().__init__(label)
            self._logic = inner

        def isCompatibleWithAlgorithm(self, provider_id, algorithm_name):  # noqa: N802 - API QGIS
            return self._logic.visible(str(provider_id), str(algorithm_name))

        def trigger(self, context):
            self._logic.trigger(str(context.providerId()), str(context.algorithmName()))

    return BridgeToolboxAction(spec_label(logic.spec), logic)


def _python_action(logic: _Logic):
    from processing.gui.ContextAction import ContextAction

    class BridgeContextAction(ContextAction):
        def __init__(self, inner):
            super().__init__()
            self._logic = inner
            self.name = spec_label(inner.spec)

        def _ids(self):
            algorithm = getattr(self, "itemData", None)
            provider = algorithm.provider() if algorithm is not None else None
            return (str(provider.id()) if provider is not None else ""), str(algorithm.name()), algorithm

        def isEnabled(self):  # noqa: N802 - API Processing
            try:
                provider_id, name, algorithm = self._ids()
            except Exception:  # noqa: BLE001 -- élément qui n'est pas un algorithme
                return False
            return self._logic.visible(provider_id, name, algorithm)

        def execute(self):
            try:
                provider_id, name, algorithm = self._ids()
            except Exception as exc:  # noqa: BLE001
                self._logic.handlers.log(f"Collections : élément illisible ({exc})")
                return
            self._logic.trigger(provider_id, name, algorithm)

        def icon(self):
            try:
                from qgis.PyQt.QtGui import QIcon

                return QIcon()
            except Exception:  # noqa: BLE001
                return None

    return BridgeContextAction(logic)


class ToolboxHooks:
    """Pose et retire nos actions ; idempotent (Plugin Reloader, reconnexion)."""

    def __init__(self):
        self.actions: list = []
        self._mechanism: Optional[str] = None

    def install(self, handlers: ToolboxHandlers) -> bool:
        self.uninstall()
        kind = mechanism()
        if kind is None:
            handlers.log("Collections : boîte à outils Processing indisponible, menu contextuel non posé")
            return False
        try:
            logics = [_Logic(spec, handlers) for spec in active_specs()]
            if kind == "cpp":
                from qgis.gui import QgsGui

                registry = QgsGui.processingGuiRegistry()
                for logic in logics:
                    action = _cpp_action(logic)
                    registry.registerProviderToolboxContextAction(ACTION_KEY, action)
                    self.actions.append(action)
            else:
                from processing.gui.ProviderActions import ProviderContextMenuActions

                actions = [_python_action(logic) for logic in logics]
                ProviderContextMenuActions.registerProviderContextMenuActions(actions)
                self.actions = actions
            self._mechanism = kind
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            handlers.log(f"Collections : menu contextuel de la boîte à outils non posé ({exc})")
            self._mechanism = kind
            self.uninstall()
            return False
        return True

    def uninstall(self) -> None:
        kind, self._mechanism = self._mechanism, None
        actions, self.actions = self.actions, []
        if kind == "cpp":
            try:
                from qgis.gui import QgsGui

                QgsGui.processingGuiRegistry().deregisterProviderToolboxContextActions(ACTION_KEY)
            except Exception:  # noqa: BLE001 -- QGIS en cours d'arrêt
                pass
        elif kind == "python" and actions:
            try:
                from processing.gui.ProviderActions import ProviderContextMenuActions
            except Exception:  # noqa: BLE001
                return
            for action in actions:
                try:
                    ProviderContextMenuActions.deregisterProviderContextMenuActions([action])
                except ValueError:
                    pass
                except Exception:  # noqa: BLE001
                    pass
