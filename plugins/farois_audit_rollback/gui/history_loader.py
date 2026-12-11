"""Read paged history in QGIS tasks, with independent PostgreSQL connections.

Only capture_connection_context touches QGIS source/auth objects, before this
module is called on the GUI thread. Workers receive a plain immutable snapshot.
"""

from ..db.qgis_connection import repository_from_connection_context

# Keep wrappers alive until QGIS invokes their completion callbacks.
_TASKS = set()


def submit_history_page(spec, parameters, finished):
    from qgis.core import QgsApplication, QgsTask

    def read_page(task):
        if task.isCanceled():
            return None
        repository = repository_from_connection_context(spec)
        try:
            if task.isCanceled():
                repository.close()
                return None
            with repository.connection.cursor() as cur:
                cur.execute("SET statement_timeout = '15s'")
            effective_parameters = dict(parameters)
            if not repository.engine_available:
                effective_parameters["cancelable_only"] = False
            page = repository.history_page(**effective_parameters)
            with repository.connection.cursor() as cur:
                cur.execute("RESET statement_timeout")
            if task.isCanceled():
                repository.close()
                return None
            return page, repository
        except Exception:
            repository.close()
            raise

    def complete(exception, result=None):
        _TASKS.discard(task)
        if result is None:
            finished(exception, None, None)
            return
        page, repository = result
        if task.isCanceled():
            repository.close()
            finished(None, None, None)
            return
        try:
            finished(exception, page, repository)
        except Exception:
            repository.close()
            raise

    task = QgsTask.fromFunction(
        "Farois — chargement de l'historique", read_page, on_finished=complete
    )
    _TASKS.add(task)
    QgsApplication.taskManager().addTask(task)
    return task
