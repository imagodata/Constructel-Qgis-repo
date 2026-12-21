"""Suspension de la publication des ressources Processing (Bridge 2.5.4).

Revue sécurité de l'IT Constructel du 21/12/2026 : tout utilisateur pouvait
publier en base un script Python ou un modèle Processing et le partager, donc
distribuer du code non validé sur les postes. Décision de Simon : le partage
libre est suspendu. Les scripts validés sont distribués par l'IT.

Interrupteur UNIQUE côté poste : ``PUBLICATION_SUSPENDUE``. À ``True`` :

* masqués : « Ajouter à la collection Bridge… », « Mettre à jour dans
  Bridge… », « Nouvelle collection Bridge… », « Ajouter à une autre
  collection Bridge… » (boîte à outils Processing et Explorateur), « Publier
  un fichier… » et « Nouvelle collection Bridge… » du sous-menu Ressources
  Constructel, bouton « Mettre à jour » du dialogue « Gérer » ;
* refusés avec un message (si un appel arrive quand même) : publier, mettre
  à jour, créer une collection, ajouter à une collection, modifier les
  réglages ou ajouter des membres d'une collection (partage) ;
* conservés : lancer les ressources déjà approuvées, la boîte de confiance,
  « Supprimer de Bridge… » sur mes ressources, et dans « Gérer » : retirer
  une ressource d'une collection, retirer des membres, quitter, supprimer une
  collection, « J'ai vu ».

La base porte la même suspension (Farois, migration 670 : EXECUTE retiré sur
les fonctions de publication et de partage) ; un appel refusé (SQLSTATE 42501
sans code de refus métier) affiche le même message, sans trace Python.

Ce module reste pur (ni Qt, ni QGIS) : il est lu à chaque appel, jamais
recopié, pour qu'un seul endroit décide. Rouvrir la publication demande une
nouvelle version du Bridge ET le retour arrière côté base (migration 670r),
sur décision de l'IT.
"""
from __future__ import annotations

PUBLICATION_SUSPENDUE = True

# Entrées de menu (bridge_toolbox_hooks.SPECS) qui publient ou ajoutent à une collection.
SUSPENDED_SPECS = frozenset({"add", "update", "new", "add_existing"})


def publication_suspended() -> bool:
    """Vrai tant que la publication et le partage sont suspendus."""
    return PUBLICATION_SUSPENDUE is True


def spec_allowed(spec: str) -> bool:
    """Une entrée de menu des collections reste-t-elle proposée ?"""
    return not (publication_suspended() and spec in SUSPENDED_SPECS)
