class QgisInterface:
    pass


class QgsMessageBarItem:
    """Bridge 1.8 revue (I9) : bandeau persistant (duree 0). Test-double :
    garde titre, texte, niveau et duree pour les assertions."""

    def __init__(self, title="", text="", level=None, duration=0, parent=None):
        self.title = title
        self.text = text
        self.level = level
        self.duration = duration


class QgsCustomProjectOpenHandler:
    """Base des gestionnaires d'ouverture de projet (QGIS >= 3.14)."""

    def __init__(self):
        pass


# --- Bridge 2.4 : collections (menus contextuels) ------------------------------------------


class _StubProcessingGuiRegistry:
    """Forme QGIS 3.28 : aucune méthode d'action contextuelle de la boîte à
    outils (les tests du mécanisme 4.4 la remplacent)."""


class _StubDataItemGuiProviderRegistry:
    def __init__(self):
        self.providers = []

    def addProvider(self, provider):
        self.providers.append(provider)

    def removeProvider(self, provider):
        self.providers = [p for p in self.providers if p is not provider]


_PROCESSING_GUI_REGISTRY = _StubProcessingGuiRegistry()
_DATA_ITEM_GUI_REGISTRY = _StubDataItemGuiProviderRegistry()


class QgsGui:
    @staticmethod
    def processingGuiRegistry():
        return _PROCESSING_GUI_REGISTRY

    @staticmethod
    def dataItemGuiProviderRegistry():
        return _DATA_ITEM_GUI_REGISTRY


class QgsDataItemGuiProvider:
    """Base vide (QGIS >= 3.6)."""

    def __init__(self):
        pass
