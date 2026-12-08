"""Fournisseur Processing « Constructel » (panneau Ressources, lots 2 et 4).

Charge les scripts et les modèles des collections du catalogue Constructel
depuis leur copie locale. Charger un script = exécuter son module : il n'est
importé qu'après un nouveau calcul de l'empreinte de la copie, égale à celle
de metadata.ini (``plan_loading`` l'a vérifiée, ``loadAlgorithms`` la
revérifie juste avant l'import). Identifiants : ``constructel:<name()>``.

Une exception à l'import d'un script (``SystemExit`` comprise), un modèle
illisible ou un nom déjà pris devient une erreur de la collection, journalisée,
sans arrêter les autres.

2.4 (lot 4) : les ressources partagées des collections suivent le catalogue
(``set_shared_plan``, plan rendu par ``bridge_resources_shared.plan_shared`` :
modèles et scripts DE CONFIANCE seulement). Leur identifiant est
``constructel:r<uuid>_<slug du nom>`` (stable, indépendant du propriétaire) ;
le nom affiché reste celui de l'auteur. Rapport indexé ``shared:<id>``.
"""
from __future__ import annotations

import importlib.util
import os
import sys

from qgis.core import (
    Qgis,
    QgsMessageLog,
    QgsProcessingAlgorithm,
    QgsProcessingModelAlgorithm,
    QgsProcessingProvider,
)

from .bridge_resources_catalog import CollectionLoad, tree_content_sha256
from .bridge_resources_shared import shared_algorithm_name
from .i18n import tr

__all__ = ["CollectionLoad", "ConstructelProvider", "PROVIDER_ID", "load_script_algorithms", "group_name"]

PROVIDER_ID = "constructel"
TAG = "Constructel Bridge"


def _log(message: str) -> None:
    QgsMessageLog.logMessage(message, TAG, Qgis.MessageLevel.Warning)


def _alg_factory():
    """Fabrique ``qgis.processing.alg`` des scripts décorés ``@alg``, ou None
    (version de QGIS sans elle, hors QGIS)."""
    try:
        from qgis.processing import alg
    except Exception:  # noqa: BLE001
        return None
    return alg if isinstance(getattr(alg, "instances", None), list) else None


def load_script_algorithms(path, module_name: str, errors: list = None) -> list:
    """Importe le script *path* sous *module_name* (inscrit dans sys.modules,
    sans écrire de bytecode) et rend une instance de chaque classe
    ``QgsProcessingAlgorithm`` qu'il définit lui-même, puis de chaque
    algorithme ``@alg`` qu'il a défini (``qgis.processing.alg.instances``,
    comme ``ScriptUtils.loadAlgorithm`` de QGIS ; la fabrique est vidée de
    ce que le script y a ajouté). Une classe qui ne s'instancie pas est
    signalée dans *errors* sans écarter les autres."""
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    factory = _alg_factory()
    before = len(factory.instances) if factory is not None else 0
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
        decorated = []
        if factory is not None:
            decorated = list(factory.instances[before:])
            del factory.instances[before:]
    algorithms = []
    for value in list(vars(module).values()):
        if (isinstance(value, type) and issubclass(value, QgsProcessingAlgorithm)
                and value is not QgsProcessingAlgorithm
                and getattr(value, "__module__", None) == module_name):
            try:
                algorithms.append(value())
            except Exception as exc:  # noqa: BLE001 -- classe de base abstraite, __init__ à arguments
                if errors is None:
                    raise
                errors.append(f"{value.__name__} : {exc.__class__.__name__}: {exc}")
    for wrapper in decorated:
        try:
            algorithms.append(wrapper.createInstance())
        except Exception as exc:  # noqa: BLE001
            if errors is None:
                raise
            errors.append(f"@alg : {exc.__class__.__name__}: {exc}")
    return algorithms


def _is_alg_wrapper(algorithm) -> bool:
    """Algorithme ``@alg`` (``AlgWrapper`` de qgis.processing.algfactory) :
    nom et groupe lus dans ``_name``, ``_group``, ``_group_id``, recopiés par
    ``createInstance``."""
    return type(algorithm).__name__ == "AlgWrapper" and all(
        hasattr(algorithm, attr) for attr in ("_name", "_group", "_group_id"))


def group_name(item) -> str:
    """Nom du groupe Processing d'une ressource partagée (sa collection, ou
    « Mes ressources hors collection »)."""
    return item.group_name or tr("res.group_mine")


def _module_name(collection, script) -> str:
    stem = "".join(ch if ch.isalnum() else "_" for ch in script.stem)
    entry_id = "".join(ch if ch.isalnum() else "_" for ch in collection.entry.id)
    return f"constructel_bridge_catalogue_{entry_id}_{collection.local_sha[:12]}_{stem}"


def _shared_module_name(item) -> str:
    return f"constructel_bridge_shared_{item.entry.row.id.replace('-', '')}_{item.entry.local_sha[:12]}"


def _shared_script_class(cls, algorithm_name: str, group: str = "", group_id: str = ""):
    """Sous-classe de *cls* dont ``name()`` rend l'identifiant stable,
    ``group()`` / ``groupId()`` la collection (si donnée) et
    ``createInstance()`` une instance d'elle-même ; ``displayName()`` hérité."""

    def name(self):
        return algorithm_name

    def create_instance(self):
        return type(self)()

    attrs = {"name": name, "createInstance": create_instance, "__module__": cls.__module__}
    if group_id:
        attrs["group"] = lambda self: group
        attrs["groupId"] = lambda self: group_id
    return type(cls.__name__, (cls,), attrs)


def _shared_script(original, algorithm_name: str, group: str, group_id: str):
    """Algorithme partagé d'un script : ``@alg`` (attributs recopiés par son
    ``createInstance``) ou classe enveloppée."""
    if _is_alg_wrapper(original):
        alg = original.createInstance()
        alg._name, alg._group, alg._group_id = algorithm_name, group, group_id
        return alg
    return _shared_script_class(type(original), algorithm_name, group, group_id)()


class SharedModelAlgorithm(QgsProcessingModelAlgorithm):
    """Modèle partagé : identifiant stable par ``name()``, nom de l'auteur par
    ``displayName()`` (``setName`` changerait aussi le nom affiché, QGIS rendant
    le même nom pour les deux)."""

    def __init__(self, path: str, algorithm_name: str, display_name: str = "", group: str = "",
                 group_id: str = ""):
        super().__init__()
        self._shared_path = path
        self._shared_name = algorithm_name
        self._shared_display = display_name
        self._shared_group = group
        self._shared_group_id = group_id
        self.loaded = bool(self.fromFile(path))
        if not display_name:
            self._shared_display = QgsProcessingModelAlgorithm.name(self)

    def name(self):
        return self._shared_name

    def displayName(self):
        return self._shared_display

    def group(self):
        return self._shared_group

    def groupId(self):
        return self._shared_group_id

    def createInstance(self):
        return SharedModelAlgorithm(self._shared_path, self._shared_name, self._shared_display,
                                    self._shared_group, self._shared_group_id)


class ConstructelProvider(QgsProcessingProvider):
    """Fournisseur « Constructel » : le contrôleur garde une référence forte
    (un fournisseur Python collecté pendant que QGIS le tient fait planter
    QGIS)."""

    def __init__(self, icon=None):
        super().__init__()
        self._plan = []
        self._shared_plan = []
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

    def set_shared_plan(self, plan) -> None:
        """2.4 : ressources partagées chargeables (``LoadableShared``)."""
        self._shared_plan = list(plan)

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
        for item in self._shared_plan:
            key = f"shared:{item.entry.row.id}"
            try:
                report[key] = self._load_shared(item)
            except Exception as exc:  # noqa: BLE001 -- jamais d'exception vers QGIS
                _log(f"Ressources : ressource partagée {item.entry.row.id} non chargée ({exc})")
                report[key] = CollectionLoad((), (), (str(exc) or exc.__class__.__name__,))
        self._report = report

    def _load_shared(self, item) -> CollectionLoad:
        """Une ressource partagée : empreinte de la copie recalculée JUSTE avant
        l'import ; script enveloppé (identifiant stable), modèle chargé par
        ``SharedModelAlgorithm``."""
        rid = item.entry.row.id
        errors = []

        def fail(message: str) -> CollectionLoad:
            errors.append(message)
            _log(f"Ressources : ressource partagée {rid} : {message}")
            return CollectionLoad((), (), tuple(errors))

        try:
            intact = tree_content_sha256(item.path) == item.entry.local_sha
        except OSError as exc:
            return fail(f"copie locale illisible ({exc})")
        if not intact:
            return fail("copie locale modifiée depuis la vérification : rien n'est importé")
        candidates = []
        group, group_id = group_name(item), getattr(item, "group_id", "")
        if item.kind == "model":
            path = os.fspath(item.path / "model.model3")
            try:
                probe = QgsProcessingModelAlgorithm()
                if not probe.fromFile(path):
                    return fail("modèle illisible")
                alg = SharedModelAlgorithm(path, shared_algorithm_name(rid, probe.name()), probe.name(),
                                           group, group_id)
            except Exception as exc:  # noqa: BLE001
                return fail(f"modèle illisible ({exc})")
            if not alg.loaded:
                return fail("modèle illisible")
            candidates.append(alg)
        else:
            problems = []
            try:
                originals = load_script_algorithms(item.path / "script.py", _shared_module_name(item), problems)
            except BaseException as exc:  # noqa: BLE001 -- SystemExit comprise
                if isinstance(exc, KeyboardInterrupt):
                    raise
                return fail(f"script.py : {exc.__class__.__name__}: {exc}")
            for problem in problems:
                fail(f"script.py : {problem}")
            for original in originals:
                try:
                    candidates.append(_shared_script(original, shared_algorithm_name(rid, original.name()),
                                                     group, group_id))
                except Exception as exc:  # noqa: BLE001 -- instanciation en échec
                    fail(f"{type(original).__name__} : {exc.__class__.__name__}: {exc}")
            if not originals and not problems:
                fail("script.py : aucun algorithme Processing (classe QgsProcessingAlgorithm ou @alg)")
        ids, names = [], []
        for alg in candidates:
            try:
                name, display = alg.name(), alg.displayName()
                added = self.addAlgorithm(alg)
            except Exception as exc:  # noqa: BLE001
                fail(f"{exc.__class__.__name__}: {exc}")
                continue
            if not added:
                fail(f"algorithme « {name} » déjà fourni")
                continue
            ids.append(f"{PROVIDER_ID}:{name}")
            names.append(display)
        return CollectionLoad(tuple(ids), tuple(names), tuple(errors))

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
            problems = []
            try:
                found = load_script_algorithms(script, _module_name(collection, script), problems)
            except BaseException as exc:  # noqa: BLE001 -- SystemExit comprise
                if isinstance(exc, KeyboardInterrupt):
                    raise
                fail(f"{script.name} : {exc.__class__.__name__}: {exc}")
                continue
            for problem in problems:
                fail(f"{script.name} : {problem}")
            for alg in found:
                candidates.append((script.name, alg))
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
        if collection.scripts and not candidates and not errors:
            # un module d'aide (importé par les autres) n'a pas d'algorithme et une
            # collection peut n'avoir que des modèles à côté : seule une collection
            # sans AUCUN algorithme (scripts et modèles) est en erreur
            fail("aucun algorithme Processing dans processing/*.py (classe QgsProcessingAlgorithm ou @alg)")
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
