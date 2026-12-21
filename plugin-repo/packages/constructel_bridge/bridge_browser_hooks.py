"""Menu contextuel de l'Explorateur QGIS (Bridge 2.4, spec Collections § 6.3) :
les mêmes entrées que la boîte à outils sur un fichier ``.py`` qui définit un
algorithme Processing ou un fichier ``.model3``.

Un fichier n'est JAMAIS importé (analyse ``ast``), sa taille est lue par
``stat`` avant toute lecture (1 Mo au plus) ; la copie locale du Bridge et les
collections Resource Sharing sont exclues. Une exception laisse le menu tel
quel (détail au journal).
"""
from __future__ import annotations

import os
from collections import OrderedDict
from typing import Optional

from . import bridge_publication
from .bridge_resources_publish import is_excluded_path, source_from_file
from .bridge_toolbox_hooks import SPEC_ADD, SPEC_MANAGE, SPEC_NEW, SPEC_UPDATE, ToolboxHandlers, spec_label
from .i18n import tr

PROVIDER_NAME = "constructel_bridge_collections"
_EXTENSIONS = {".py": "script", ".model3": "model"}
_CACHE_SIZE = 64
# (chemin, taille, date) -> source ou None : le fichier n'est relu et réanalysé
# que s'il a changé (clic droit répété sur un gros script).
_CACHE: "OrderedDict[tuple, object]" = OrderedDict()


def _cached_source(path: str):
    try:
        info = os.stat(path)
    except OSError:
        return None
    key = (os.path.normcase(os.path.abspath(path)), info.st_size, info.st_mtime_ns)
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]
    source = source_from_file(path)
    _CACHE[key] = source
    while len(_CACHE) > _CACHE_SIZE:
        _CACHE.popitem(last=False)
    return source


def _run(handlers: ToolboxHandlers, spec: str, source) -> None:
    try:
        if not bridge_publication.spec_allowed(spec):
            handlers.error(tr("coll.publication_suspended"))
            return
        if spec == SPEC_ADD:
            handlers.add(source)
        elif spec == SPEC_UPDATE:
            handlers.update(source)
        elif spec == SPEC_NEW:
            handlers.new(source)
        elif handlers.manage is not None:
            handlers.manage()
    except Exception as exc:  # noqa: BLE001
        handlers.log(f"Collections : « {spec} » en échec depuis l'Explorateur ({exc})")
        handlers.error(tr("coll.err_unexpected"))


def populate_menu(handlers: ToolboxHandlers, profile_dir: str, item, menu, selected_items) -> None:
    """Entrées « … Bridge » d'un fichier publiable ; rien sinon."""
    try:
        if selected_items is not None and len(selected_items) > 1:
            return
        # 2.5.4 : publication suspendue -> aucune entrée sur un fichier (toutes publient
        # depuis ce fichier ; « Gérer » reste dans le sous-menu Ressources Constructel)
        if bridge_publication.publication_suspended():
            return
        path = str(item.path() or "")
        stem, ext = os.path.splitext(os.path.basename(path))
        kind = _EXTENSIONS.get(ext.lower())
        if not path or kind is None or is_excluded_path(path, profile_dir):
            return
        # contrôles sans lecture d'abord (connexion, base 629, doublon du catalogue)
        if not handlers.eligible(kind, stem, path):
            return
        source = _cached_source(path)
        if source is None:
            return
        specs = [SPEC_UPDATE if handlers.choice(source) == SPEC_UPDATE else SPEC_ADD, SPEC_NEW]
        if handlers.manage is not None:
            specs.append(SPEC_MANAGE)
        menu.addSeparator()
        for spec in specs:
            action = menu.addAction(spec_label(spec))
            action.triggered.connect(lambda _checked=False, s=spec, src=source: _run(handlers, s, src))
    except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers l'Explorateur
        handlers.log(f"Collections : menu de l'Explorateur non complété ({exc})")


def make_provider(handlers: ToolboxHandlers, profile_dir: str):
    """Instance d'une sous-classe de ``QgsDataItemGuiProvider`` (fabrique :
    la classe vient de ``qgis.gui`` au moment de l'installation)."""
    from qgis.gui import QgsDataItemGuiProvider

    class BridgeCollectionsBrowserProvider(QgsDataItemGuiProvider):
        def __init__(self):
            super().__init__()
            self._handlers = handlers
            self._profile_dir = profile_dir

        def name(self):
            return PROVIDER_NAME

        def populateContextMenu(self, item, menu, selectedItems, context):  # noqa: N802,N803 - API QGIS
            populate_menu(self._handlers, self._profile_dir, item, menu, selectedItems)

    return BridgeCollectionsBrowserProvider()


class BrowserHooks:
    """Pose et retire notre fournisseur ; idempotent ; référence forte gardée."""

    def __init__(self):
        self._provider = None

    def install(self, handlers: ToolboxHandlers, profile_dir: str) -> bool:
        self.uninstall()
        try:
            from qgis.gui import QgsGui

            provider = make_provider(handlers, profile_dir)
            QgsGui.dataItemGuiProviderRegistry().addProvider(provider)
        except Exception as exc:  # noqa: BLE001 -- jamais bloquant
            handlers.log(f"Collections : menu de l'Explorateur non posé ({exc})")
            return False
        self._provider = provider
        return True

    def uninstall(self) -> None:
        provider: Optional[object] = self._provider
        self._provider = None
        if provider is None:
            return
        try:
            from qgis.gui import QgsGui

            QgsGui.dataItemGuiProviderRegistry().removeProvider(provider)
        except Exception:  # noqa: BLE001 -- QGIS en cours d'arrêt
            pass
