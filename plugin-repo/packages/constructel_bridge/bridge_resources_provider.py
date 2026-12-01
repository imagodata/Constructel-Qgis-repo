"""Fournisseur Processing « Constructel » (panneau Ressources, lot 2).

Charge les scripts et les modèles des collections du catalogue Constructel
depuis leur copie locale. Charger un script = exécuter son module : il n'est
importé qu'après un nouveau calcul de l'empreinte de la copie, égale à celle
de metadata.ini (``plan_loading`` l'a vérifiée, ``loadAlgorithms`` la
revérifie juste avant l'import). Identifiants : ``constructel:<name()>``.

Une exception à l'import d'un script (``SystemExit`` comprise), un modèle
illisible ou un nom déjà pris devient une erreur de la collection, journalisée,
sans arrêter les autres.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from dataclasses import dataclass

from qgis.core import (
    Qgis,
    QgsMessageLog,
    QgsProcessingAlgorithm,
    QgsProcessingModelAlgorithm,
    QgsProcessingProvider,
)

from .bridge_resources_catalog import tree_content_sha256

PROVIDER_ID = "constructel"
TAG = "Constructel Bridge"


@dataclass(frozen=True)
class CollectionLoad:
    algorithm_ids: tuple
    display_names: tuple
    errors: tuple


def _log(message: str) -> None:
    QgsMessageLog.logMessage(message, TAG, Qgis.MessageLevel.Warning)


def load_script_algorithms(path, module_name: str) -> list:
    """Importe le script *path* sous *module_name* (inscrit dans sys.modules,
    sans écrire de bytecode) et rend une instance de chaque classe
    ``QgsProcessingAlgorithm`` qu'il définit lui-même."""
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.modules[module_name] = module  # dataclasses et pickle relisent sys.modules
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    finally:
        sys.dont_write_bytecode = previous
    algorithms = []
    for value in list(vars(module).values()):
        if (isinstance(value, type) and issubclass(value, QgsProcessingAlgorithm)
                and value is not QgsProcessingAlgorithm
                and getattr(value, "__module__", None) == module_name):
            algorithms.append(value())
    return algorithms


def _module_name(collection, script) -> str:
    stem = "".join(ch if ch.isalnum() else "_" for ch in script.stem)
    entry_id = "".join(ch if ch.isalnum() else "_" for ch in collection.entry.id)
    return f"constructel_bridge_catalogue_{entry_id}_{collection.local_sha[:12]}_{stem}"


class ConstructelProvider(QgsProcessingProvider):
    """Fournisseur « Constructel » : le contrôleur garde une référence forte
    (un fournisseur Python collecté pendant que QGIS le tient fait planter
    QGIS)."""

    def __init__(self, icon=None):
        super().__init__()
        self._plan = []
        self._report = {}
        self._icon = icon

    def id(self):
        return PROVIDER_ID

    def name(self):
        return "Constructel"

    def longName(self):
        return "Constructel Bridge"

    def icon(self):
        if self._icon is not None:
            return self._icon
        return QgsProcessingProvider.icon(self)

    def set_plan(self, plan) -> None:
        self._plan = list(plan)

    def load_report(self) -> dict:
        return dict(self._report)

    def loadAlgorithms(self):
        report = {}
        for collection in self._plan:
            try:
                report[collection.entry.id] = self._load_collection(collection)
            except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers QGIS
                _log(f"Ressources : collection {collection.entry.id} non chargée ({exc})")
                report[collection.entry.id] = CollectionLoad((), (), (str(exc) or exc.__class__.__name__,))
        self._report = report

    def _load_collection(self, collection) -> CollectionLoad:
        ids, names, errors = [], [], []

        def fail(message: str) -> None:
            errors.append(message)
            _log(f"Ressources : {collection.entry.id} : {message}")

        try:
            intact = tree_content_sha256(collection.path) == collection.local_sha
        except OSError as exc:
            intact = False
            fail(f"copie locale illisible ({exc})")
        if not intact:
            if not errors:
                fail("copie locale modifiée depuis la vérification : rien n'est importé")
            return CollectionLoad((), (), tuple(errors))
        candidates = []
        for script in collection.scripts:
            try:
                for alg in load_script_algorithms(script, _module_name(collection, script)):
                    candidates.append((script.name, alg))
            except BaseException as exc:  # noqa: BLE001 -- SystemExit comprise
                if isinstance(exc, KeyboardInterrupt):
                    raise
                fail(f"{script.name} : {exc.__class__.__name__}: {exc}")
        for model in collection.models:
            alg = QgsProcessingModelAlgorithm()
            try:
                ok = alg.fromFile(os.fspath(model))
            except Exception as exc:  # noqa: BLE001
                ok = False
                fail(f"{model.name} : {exc}")
            if ok:
                candidates.append((model.name, alg))
            elif not errors or not errors[-1].startswith(model.name):
                fail(f"{model.name} : modèle illisible")
        for source, alg in candidates:
            try:
                name, display = alg.name(), alg.displayName()
                added = self.addAlgorithm(alg)
            except Exception as exc:  # noqa: BLE001
                fail(f"{source} : {exc}")
                continue
            if not added:
                fail(f"{source} : algorithme « {name} » déjà fourni par une autre collection")
                continue
            ids.append(f"{PROVIDER_ID}:{name}")
            names.append(display)
        return CollectionLoad(tuple(ids), tuple(names), tuple(errors))
