"""Task ownership and cancellation without QGIS or a real PostgreSQL server."""

import sys
import threading
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest
from plugins.farois_audit_rollback.db.qgis_connection import ConnectionContext

from plugins.farois_audit_rollback.gui import history_loader as loader


@pytest.fixture
def tasks(monkeypatch):
    scheduled = []

    class Task:
        def __init__(self, label, work, on_finished):
            self.label, self.work, self.on_finished = label, work, on_finished
            self.canceled = False
            self.result, self.exception = None, None

        def isCanceled(self):
            return self.canceled

        def cancel(self):
            self.canceled = True

        def run(self):
            try:
                self.result = self.work(self)
            except Exception as exc:
                self.exception = exc

        def complete(self):
            self.on_finished(self.exception, self.result)

    core = ModuleType("qgis.core")
    core.QgsTask = SimpleNamespace(fromFunction=Task)
    core.QgsApplication = SimpleNamespace(
        taskManager=lambda: SimpleNamespace(addTask=scheduled.append)
    )
    monkeypatch.setitem(sys.modules, "qgis", ModuleType("qgis"))
    monkeypatch.setitem(sys.modules, "qgis.core", core)
    yield scheduled
    for task in scheduled:
        loader._TASKS.discard(task)


@pytest.fixture
def repository(monkeypatch):
    repo = Mock()
    repo.engine_available = True
    repo.connection.cursor.return_value.__enter__ = Mock(return_value=Mock())
    repo.connection.cursor.return_value.__exit__ = Mock(return_value=False)
    repo.history_page.return_value = {"items": [{"change_id": "row-1"}], "next_cursor": None}
    factory = Mock(return_value=repo)
    monkeypatch.setattr(loader, "repository_from_connection_context", factory)
    return repo, factory


def submit(callback):
    spec = ConnectionContext("service=qa password=never-log-this", {"sslkey": "/private/key"}, "wyre", "structures")
    task = loader.submit_history_page(spec, {"limit": 200, "user": "Alice"}, callback)
    return task, spec


def test_submission_does_no_database_or_widget_work_before_task_runs(tasks, repository):
    repo, factory = repository
    finished = Mock()
    task, spec = submit(finished)
    assert tasks == [task] and task in loader._TASKS
    assert "never-log-this" not in repr(spec) and "/private/key" not in repr(spec)
    factory.assert_not_called()
    finished.assert_not_called()
    repo.history_page.assert_not_called()


def test_worker_reads_bounded_page_then_transfers_owned_connection_on_completion(tasks, repository):
    repo, factory = repository
    gui_thread = threading.get_ident()
    worker_threads, callback_threads = [], []
    factory.side_effect = lambda spec: (worker_threads.append(threading.get_ident()), repo)[1]
    finished = Mock(side_effect=lambda *args: callback_threads.append(threading.get_ident()))
    task, spec = submit(finished)
    worker = threading.Thread(target=task.run)
    worker.start()
    worker.join(timeout=3)
    assert not worker.is_alive()
    assert worker_threads and worker_threads[0] != gui_thread
    factory.assert_called_once_with(spec)
    repo.history_page.assert_called_once_with(limit=200, user="Alice")
    statements = [
        call.args[0] for call in repo.connection.cursor.return_value.__enter__.return_value.execute.call_args_list
    ]
    assert statements == ["SET statement_timeout = '15s'", "RESET statement_timeout"]
    finished.assert_not_called()
    task.complete()
    finished.assert_called_once_with(None, repo.history_page.return_value, repo)
    assert callback_threads == [gui_thread]
    assert task not in loader._TASKS
    repo.close.assert_not_called()  # The receiving GUI now owns it.


@pytest.mark.parametrize("phase", ["before_run", "after_connect", "after_read", "before_callback"])
def test_cancel_at_any_stage_drops_results_and_closes_created_connection(tasks, repository, phase):
    repo, factory = repository
    finished = Mock()
    task, _ = submit(finished)
    if phase == "before_run":
        task.cancel()
    elif phase == "after_connect":
        factory.side_effect = lambda spec: (task.cancel(), repo)[1]
    elif phase == "after_read":
        repo.history_page.side_effect = lambda **params: (task.cancel(), {"items": [], "next_cursor": None})[1]
    task.run()
    if phase == "before_callback":
        task.cancel()
    task.complete()
    finished.assert_called_once_with(None, None, None)
    assert task not in loader._TASKS
    if phase == "before_run":
        factory.assert_not_called()
        repo.close.assert_not_called()
    else:
        repo.close.assert_called_once()
    if phase in {"before_run", "after_connect"}:
        repo.history_page.assert_not_called()


@pytest.mark.parametrize("phase", ["connect", "read", "reset_timeout"])
def test_errors_release_task_and_do_not_transfer_failed_repository(tasks, repository, phase):
    repo, factory = repository
    error = RuntimeError("synthetic database failure")
    if phase == "connect":
        factory.side_effect = error
    elif phase == "read":
        repo.history_page.side_effect = error
    else:
        execute = repo.connection.cursor.return_value.__enter__.return_value.execute
        execute.side_effect = [None, error]
    finished = Mock()
    task, _ = submit(finished)
    task.run()
    task.complete()
    finished.assert_called_once_with(error, None, None)
    assert task not in loader._TASKS
    if phase != "connect":
        repo.close.assert_called_once()


def test_receiver_exception_does_not_leak_successful_connection(tasks, repository):
    repo, _ = repository
    task, _ = submit(Mock(side_effect=RuntimeError("panel disappeared")))
    task.run()
    with pytest.raises(RuntimeError, match="panel disappeared"):
        task.complete()
    repo.close.assert_called_once()
    assert task not in loader._TASKS


def test_stale_cancelable_filter_is_cleared_on_server_without_engine(tasks, repository):
    repo, _ = repository
    repo.engine_available = False
    parameters = {"limit": 200, "user": "Alice", "cancelable_only": True}
    spec = ConnectionContext("service=qa", {}, "wyre", "structures")
    finished = Mock()
    task = loader.submit_history_page(spec, parameters, finished)
    task.run()
    task.complete()
    repo.history_page.assert_called_once_with(limit=200, user="Alice", cancelable_only=False)
    assert parameters["cancelable_only"] is True  # Never mutate the caller's query snapshot.
    finished.assert_called_once_with(None, repo.history_page.return_value, repo)
