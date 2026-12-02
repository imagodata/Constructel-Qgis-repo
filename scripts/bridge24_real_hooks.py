"""Ad hoc API integration checks, real QGIS/Qt, no database or network."""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path[:0] = ['/usr/share/qgis/python/plugins', '/repo/plugin-repo/packages']
from qgis.core import Qgis, QgsApplication, QgsProcessingAlgorithm, QgsProcessingProvider, QgsProcessingModelAlgorithm, QgsDataItem
from qgis.testing import start_app
from qgis.gui import QgsGui
from qgis.PyQt.QtWidgets import QMenu
app = start_app()
from processing.core.Processing import Processing
Processing.initialize()
from constructel_bridge import bridge_toolbox_hooks as th
from constructel_bridge import bridge_browser_hooks as bh

folder = Path(tempfile.mkdtemp(prefix='bridge-real-hooks-'))
script = folder / 'bridge_smoke_script.py'
script.write_text('from qgis.core import QgsProcessingAlgorithm\nclass TestAlgorithm(QgsProcessingAlgorithm):\n    pass\n', encoding='utf8')
model_path = folder / 'bridge_smoke_model.model3'
native_model = QgsProcessingModelAlgorithm()
native_model.setName('bridge_smoke_model')
native_model.setGroup('Smoke')
assert native_model.toFile(str(model_path))

class Script(QgsProcessingAlgorithm):
    def name(self): return 'bridge_smoke_script'
    def displayName(self): return 'Bridge Smoke Script'
    def createInstance(self): return Script()
    def initAlgorithm(self, config=None): pass
    def processAlgorithm(self, parameters, context, feedback): return {}

class Provider(QgsProcessingProvider):
    def __init__(self, pid):
        super().__init__()
        self.pid = pid
    def id(self): return self.pid
    def name(self): return self.pid
    def loadAlgorithms(self):
        if self.pid == 'script': self.addAlgorithm(Script())
        else:
            model = QgsProcessingModelAlgorithm()
            model.setName('bridge_smoke_model')
            model.setGroup('Smoke')
            if self.pid == 'model':
                assert model.fromFile(str(model_path))
            self.addAlgorithm(model)

registry = QgsApplication.processingRegistry()
providers = []
for pid in ['script', 'model', 'project']:
    existing = registry.providerById(pid)
    if existing is not None: registry.removeProvider(existing)
    p = Provider(pid)
    assert registry.addProvider(p)
    providers.append(p)

# Inject only script-folder lookup; registry, actions, types and model
# serialization remain the real QGIS objects.
th._script_path = lambda name: str(script) if name == 'bridge_smoke_script' else None
calls = []
handlers = th.ToolboxHandlers(
    eligible=lambda *args: True,
    choice=lambda source: 'add',
    add=lambda source: calls.append(('add', source)),
    update=lambda source: calls.append(('update', source)),
    new=lambda source: calls.append(('new', source)),
    manage=lambda: calls.append(('manage', None)),
    log=lambda message: calls.append(('log', message)),
    error=lambda message: calls.append(('error', message)),
)
kind = th.mechanism()
print('QGIS', Qgis.QGIS_VERSION, 'MECHANISM', kind, flush=True)
hooks = th.ToolboxHooks()
assert hooks.install(handlers), calls
assert len(hooks.actions) == 4
assert hooks.install(handlers), calls
assert len(hooks.actions) == 4
if kind == 'cpp':
    gui_registry = QgsGui.processingGuiRegistry()
    assert len(gui_registry.toolboxContextActionsForProvider(th.ACTION_KEY)) == 4
    all_before = list(gui_registry.toolboxContextActions())
    foreign_before = [a for a in all_before if a not in hooks.actions]
else:
    from processing.gui.ProviderActions import ProviderContextMenuActions
    foreign_before = [a for a in ProviderContextMenuActions.actions if a not in hooks.actions]

for pid in ['script', 'model', 'project']:
    name = 'bridge_smoke_script' if pid == 'script' else 'bridge_smoke_model'
    algorithm = registry.algorithmById(pid + ':' + name)
    assert algorithm is not None, (pid, name)
    shown = []
    for action in hooks.actions:
        if kind == 'cpp':
            enabled = action.isCompatibleWithAlgorithm(pid, name)
            label = action.actionName()
        else:
            action.setData(algorithm, None)
            enabled = action.isEnabled()
            label = action.name
        if enabled: shown.append(label)
    assert len(shown) == 3, (pid, shown, calls)
    add = next(a for a in hooks.actions if a._logic.spec == 'add')
    if kind == 'cpp':
        add.trigger(SimpleNamespace(providerId=lambda: pid, algorithmName=lambda: name, parentWidget=lambda: None))
    else:
        add.setData(algorithm, None)
        add.execute()
    assert calls[-1][0] == 'add', calls
    assert calls[-1][1].kind == ('script' if pid == 'script' else 'model')
    assert calls[-1][1].path or calls[-1][1].content
    print('TOOLBOX OK', pid, shown, flush=True)

browser = bh.BrowserHooks()
assert browser.install(handlers, str(folder / 'profile'))
assert browser.install(handlers, str(folder / 'profile'))
for path in [script, model_path]:
    menu = QMenu()
    item = QgsDataItem(QgsDataItem.Type.Custom, None, path.name, str(path))
    browser._provider.populateContextMenu(item, menu, [item], None)
    actionable = [a for a in menu.actions() if not a.isSeparator()]
    assert len(actionable) == 3, (path, [a.text() for a in menu.actions()], calls)
    actionable[0].trigger()
    assert calls[-1][0] == 'add', calls
    print('BROWSER OK', path.suffix, [a.text() for a in actionable], flush=True)
browser.uninstall()
hooks.uninstall()
if kind == 'cpp':
    assert len(gui_registry.toolboxContextActionsForProvider(th.ACTION_KEY)) == 0
    assert all(a in gui_registry.toolboxContextActions() for a in foreign_before)
else:
    assert all(a in ProviderContextMenuActions.actions for a in foreign_before)
print('HOOKS REAL OK', Qgis.QGIS_VERSION, kind, flush=True)
