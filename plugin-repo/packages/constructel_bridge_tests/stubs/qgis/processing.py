"""Doublure de ``qgis.processing`` (Bridge 2.4.2) : fabrique ``alg`` des
scripts décorés, fidèle à ``python/processing/algfactory.py`` de QGIS (3.28 à
master) pour ce que le fournisseur Constructel en lit : ``alg.instances``
(liste des ``AlgWrapper`` définis à l'import), attributs ``_name``,
``_display``, ``_group``, ``_group_id`` et ``createInstance`` qui les recopie."""
from qgis.core import QgsProcessingAlgorithm


class AlgWrapper(QgsProcessingAlgorithm):
    def __init__(self, name=None, display=None, group=None, group_id=None, inputs=None, outputs=None, func=None,
                 help=None, icon=None):
        super().__init__()
        self._name = name
        self._display = display
        self._group = group
        self._group_id = group_id
        self._inputs = dict(inputs or {})
        self._outputs = dict(outputs or {})
        self._func = func
        self._help = help
        self._icon = icon

    def define(self, name, label, group, group_label, help=None, icon=None):
        self._name = name
        self._display = label
        self._group = group_label
        self._group_id = group
        self._help = help
        self._icon = icon

    def set_func(self, func):
        self._func = func

    def end(self):
        pass

    def name(self):
        return self._name

    def displayName(self):
        return self._display

    def group(self):
        return self._group

    def groupId(self):
        return self._group_id

    def createInstance(self):
        return AlgWrapper(self._name, self._display, self._group, self._group_id, inputs=self._inputs,
                          outputs=self._outputs, func=self._func, help=self._help, icon=self._icon)


class ProcessingAlgFactory:
    def __init__(self):
        self._current = None
        self.instances = []

    @property
    def current(self):
        return self._current

    def __call__(self, *args, **kwargs):
        return self._define(*args, **kwargs)

    def _pop(self):
        self.instances.append(self._current)
        self._current = None

    def _define(self, *args, **kwargs):
        self._current = AlgWrapper()
        self._current.define(*args, **kwargs)

        def dec(f):
            self._current.set_func(f)
            self._current.end()
            self._pop()
            return f

        return dec

    def input(self, *args, **kwargs):
        def dec(f):
            return f

        return dec

    def output(self, *args, **kwargs):
        def dec(f):
            return f

        return dec


alg = ProcessingAlgFactory()
