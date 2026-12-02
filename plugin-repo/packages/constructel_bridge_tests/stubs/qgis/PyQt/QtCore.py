class Qt:
    class AlignmentFlag:
        AlignCenter = 0x84
        AlignLeft = 0x1
        AlignRight = 0x2

    AlignCenter = AlignmentFlag.AlignCenter

    class DockWidgetArea:
        LeftDockWidgetArea = 0x1
        RightDockWidgetArea = 0x2

    class ItemDataRole:          # 2.4 : charge utile des lignes du dock
        UserRole = 0x0100

    class ContextMenuPolicy:     # 2.4 : menu contextuel du dock
        CustomContextMenu = 3


class QLocale:
    pass


class QTimer:
    """singleShot enregistre le rappel ; les tests l'executent (run_pending)."""
    _pending = []

    @staticmethod
    def singleShot(_msec, callback):
        QTimer._pending.append(callback)

    @staticmethod
    def run_pending():
        pending, QTimer._pending = QTimer._pending, []
        for callback in pending:
            callback()


class QSize:
    def __init__(self, *_args):
        pass


class QEvent:
    """Evenement minimal : type() seulement (fenetre d'accueil, 2.3.1)."""

    class Type:
        WindowActivate = 24
        ActivationChange = 99

    def __init__(self, kind=0):
        self._kind = kind

    def type(self):
        return self._kind
