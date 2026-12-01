# Constructel Bridge — collections de ressources : partage intégré, clic droit « Ajouter à la collection »

Date : 2026-12-01 (soir) · Base : Bridge 2.3.0 publié (`qgis_repo` 9b63fab), Farois `main` e672fda34 (migration 628 mergée, pas encore jouée en prod au moment de l'écriture).
**Amende** `2026-12-01-bridge-ressources-processing-design.md` (dite « spec Ressources ») : ce document **remplace** ses § 8.3 (partage en base), § 8.7 (publier, partager) et les lignes 4 et 5 de son § 9 ; tout le reste de la spec Ressources reste en vigueur (catalogue, copie locale, fournisseur, confiance par version, décisions 1 à 12).

## 1. Intention

Simon veut que partager un script ou un modèle soit **intégré au Bridge et immédiat** : depuis QGIS, un clic droit « Ajouter à la collection… » là où l'on voit ses outils, une collection qu'on gère depuis le Bridge, liée à un projet ou non. Plus de dépôt, de `metadata.ini` ni de PR pour partager entre collègues (le catalogue officiel reste le canal de l'équipe SIG pour « tout le monde »).

## 2. Décisions de Simon (01/12, soir) — suite de la numérotation de la spec Ressources

13. **Collection = groupe nommé qui porte le partage** (« Outils GoFiber », « Mes brouillons »…) : nom, description, visibilité (moi seul / projet métier / personnes choisies / projet QGIS). Ajouter une ressource à une collection la partage comme elle.
14. **Clic droit « Ajouter à la collection… » à quatre endroits** : boîte à outils Processing, Explorateur QGIS, modeleur graphique et éditeur de scripts, dock Ressources.
15. **Propriétaire + contributeurs** : le propriétaire d'une collection désigne des contributeurs (personnes choisies) qui peuvent y ajouter et en retirer **leurs** ressources. Seul le propriétaire renomme, change la description et la visibilité, gère les contributeurs, supprime la collection. Une ressource n'est toujours modifiée que par son auteur (décision du 01/12 « pas de can_edit » maintenue).
16. **Approche A** : migration **629** au-dessus de la 628 ; les collections deviennent le **seul** chemin de partage ; les champs et fonctions de partage par ressource de la 628 sont retirés.
17. **Modeleur et éditeur de scripts** : petit essai jetable (spike) sous QGIS 3.28 et 4.x avant de promettre l'accroche, faute de point d'extension officiel ; repli : enregistrer puis clic droit dans la boîte à outils.
18. **Projet métier d'une collection = deux réglages, comme la 583** : « Projet métier », fixé à la création, **restreint** la collection à ses ayants droit ; la case « Partager avec tous les ayants droit » (`share_project`), modifiable à tout moment, **élargit** à tous. Une collection « GOFIBER, seulement 3 personnes » est donc possible.
19. **Élargissement : auteurs prévenus dans le dock** : le propriétaire voit un avertissement nommant les autres auteurs avant de valider ; chaque auteur voit ensuite un badge « visibilité élargie » sur sa ressource, avec « Retirer de la collection » en un clic. Comptent comme élargissement : cocher « Partager avec tous les ayants droit », ajouter un lecteur ou un contributeur, rattacher un projet QGIS. La croissance naturelle d'un public (nouveaux ayants droit du projet métier, nouveaux lecteurs du projet QGIS) est acceptée sans badge.
20. **Menu contextuel de la boîte à outils Processing** (01/12, soir) : sur les scripts et les modèles de l'utilisateur, trois entrées — « Ajouter à la collection Bridge… » (ou « Mettre à jour dans… » si la ressource est déjà publiée), « Nouvelle collection… » et « Gérer les collections… ». Créer et gérer une collection est donc possible **depuis la boîte à outils**, pas seulement depuis le dock. Une collection est liée à un projet métier ou non (projet métier fixé à la création, case « Partager avec tous les ayants droit », décision 18). C'est l'accroche à livrer en premier.

## 3. Objectifs

- Publier un script ou un modèle dans une collection en un clic droit + un dialogue, depuis les quatre endroits de la décision 14 (le quatrième sous réserve du spike).
- Créer une collection à la volée depuis ce dialogue.
- Mettre à jour une ressource déjà publiée depuis le même clic droit (« Mettre à jour dans… »).
- Gérer une collection depuis le dock : renommer, description, visibilité, contributeurs, ressources (retirer, mettre à jour, versions), supprimer.
- Voir dans le dock les ressources regroupées par collection, chacune avec sa visibilité lisible.

## 4. Non-objectifs

- Pas de partage « tout le monde » (décision 8) : aucune visibilité « tous les utilisateurs ».
- Pas de re-partage : on n'ajoute à une collection que **ses propres** ressources.
- Pas d'édition d'une ressource par un autre que son auteur (ni contributeur, ni propriétaire de la collection).
- Pas de promotion d'une collection vers le catalogue officiel depuis le Bridge (l'équipe SIG reprend à la main, spec Ressources).
- Pas de symboles/SVG de bibliothèque (lot 7 de la spec Ressources, inchangé).

## 5. Anti-objectifs

- Une ressource devient visible d'un public que son auteur n'a pas choisi (re-partage, contributeur qui ajoute la ressource d'un autre, élargissement silencieux de la visibilité d'une collection contenant des ressources d'autrui sans que leurs auteurs le sachent — voir § 6.4).
- Une collection rattachée à un projet métier est visible hors de ses ayants droit, même via un contributeur ou un membre nommé (invariant du lot 3 étendu aux collections).
- Le clic droit propose « Ajouter à la collection » sur un outil qui n'est pas un script ou un modèle de l'utilisateur (algorithme natif, outil du catalogue, ressource d'autrui).
- Supprimer une collection supprime des ressources.
- L'accroche dans le modeleur ou l'éditeur fait planter QGIS ou casse ces fenêtres sur une version de QGIS (d'où le spike, décision 17).
- Toutes les anti-objectifs de la spec Ressources § 4 restent en vigueur (confiance par version, base sans tables, 42501 brut…).

## 6. Conception

### 6.1 Vocabulaire

- **Collection** : groupe nommé de ressources, propriété d'un login (unicité du nom par propriétaire), avec une visibilité et des contributeurs.
- **Visibilité d'une collection** : propriétaire ∪ contributeurs ∪ lecteurs nommés ∪ ayants droit du projet métier rattaché ∪ lecteurs du projet QGIS rattaché. Une collection sans rattachement ni membre est **privée**.
- **Visibilité d'une ressource** : son auteur ∪ l'union des visibilités des collections qui la contiennent.
- Interface : « collection » (jamais « dossier » ni « dépôt ») ; « contributeur », « lecteur ».

### 6.2 Base (Farois, migration 629, lot 3b)

Proposition de modèle (noms au constructeur) :

- `projet.processing_collections` : `id`, `name` (unique par propriétaire), `description`, `owner` (login) et `owner_user_id` (uuid, même résolution que la 628), `projet_id` (nullable, fixé à la création, **restreint**), `share_project` (booléen modifiable, **élargit** à tous les ayants droit, exige `projet_id`, décision 18), `attached_qgis_project` (nullable, exige le droit de **modifier** ce projet QGIS au rattachement, comme en 628), `version` (concurrence), horodatages.
- `projet.processing_collection_members` : `collection_id`, `username`, `user_id`, `role` (`reader` | `contributor`).
- `projet.processing_collection_items` : `collection_id`, `resource_id`, `added_by_user_id`, `added_at` ; une ressource peut être dans plusieurs collections.
- **RLS** : prédicat de lecture des collections = § 6.1, avec l'**invariant projet métier** : si `projet_id` est posé, seul un ayant droit de ce projet (ou le propriétaire) voit la collection, même s'il est membre. Le prédicat de lecture des ressources de la 628 devient : auteur ∪ ∃ item dans une collection visible.
- **Écriture** par fonctions `SECURITY DEFINER` réservées au login nominatif (refus SQLSTATE + HINT `PRES_*`, comme en 628) :
  - créer / modifier (nom, description, visibilité, rattachements) / supprimer une collection : propriétaire seul ;
  - gérer les membres : propriétaire seul ;
  - ajouter un item : l'auteur de la ressource **et** propriétaire ou contributeur de la collection ;
  - retirer un item : l'auteur de la ressource, ou le propriétaire de la collection ;
  - supprimer une collection supprime ses items et ses membres, jamais ses ressources.
- **Membres et éligibilité** : dans une collection rattachée à un projet métier, un lecteur ou un contributeur doit être ayant droit de ce projet (refus `PRES_NOT_ELIGIBLE`, comme en 628).
- **Fin de contribution** (choix du cadrage, § 9) : quand un contributeur quitte la collection, en est retiré, ou perd ses droits sur le projet métier rattaché, **ses ressources sont retirées de cette collection** (la règle « ajouter = auteur et contributeur » reste vraie après coup ; il ne garde pas de ressource dans une collection qu'il ne voit plus). La perte de droits sur le projet métier est constatée par la fonction qui synchronise les droits du registre (583/573) ou, à défaut, à la lecture (item ignoré tant que l'auteur n'est plus éligible) — au constructeur de choisir, en le justifiant.
- **Élargissement** (décision 19) : la 629 garde, par item, la visibilité au moment de l'ajout (ou un horodatage de dernier élargissement de la collection comparé à `added_at`), de façon que la lecture expose à l'auteur un indicateur « visibilité élargie depuis l'ajout » ; l'auteur l'acquitte en retirant sa ressource ou par un geste « J'ai vu » (au constructeur).
- **Départ d'un collaborateur** : ses collections suivent le transfert et la purge de la 583 comme les ressources (décision 9) ; un login purgé est retiré des membres ; ses ressources transférées sont **retirées des collections dont le successeur n'est ni propriétaire ni contributeur** (choix du cadrage, § 9 : le successeur n'hérite d'aucun public qu'il n'a pas choisi ; il les remet s'il le souhaite) ; la purge reste bloquée tant que le compte possède des collections ou des ressources (règle du lot 3).
- **Retrait du partage par ressource de la 628** : colonnes `projet_id`, `share_project`, `attached_qgis_project`, table `processing_resource_shares`, déclencheur de détachement et fonctions de partage/rattachement par ressource retirés ; `fn_processing_resources_visible()` garde ses colonnes de confiance (`updated_by_user_id`, `session_user_id`) et ajoute la liste des collections visibles de chaque ressource. La 629 **refuse de s'appliquer** (message clair) si l'une de ces colonnes/tables porte des données : attendu vide, aucun client ne les écrit avant le lot 5.
- Audit : événements `PROC_COLLECTION_*` (création, modification, membres, items, suppression, transfert), 30 caractères au plus.
- Garde `check_projet_schema.sql` étendue aux nouvelles politiques (patron P13 de la 628 : expressions exactes).

### 6.3 Bridge — où apparaît « Ajouter à la collection… »

| Endroit | Accroche (QGIS 3.28 → 4.99) | Sur quoi |
|---|---|---|
| Boîte à outils Processing | actions contextuelles des fournisseurs « Scripts » et « Modèles » (mécanisme des actions « Modifier le script ») ; modèles du projet compris | scripts et modèles **de l'utilisateur** |
| Explorateur QGIS | fournisseur d'interface d'éléments de l'Explorateur (`QgsDataItemGuiProvider`) | fichiers `.py` contenant un `QgsProcessingAlgorithm`, fichiers `.model3` |
| Modeleur, éditeur de scripts | **à confirmer par le spike** (décision 17) : greffe d'un bouton à l'ouverture de la fenêtre | le modèle / script en cours (enregistré d'abord) |
| Dock Ressources | menu contextuel des lignes et des en-têtes de collection | ressources de l'utilisateur, fichiers ajoutés |

**Boîte à outils, trois entrées (décision 20)** : « Ajouter à la collection Bridge… » (ou « Mettre à jour dans… »), « Nouvelle collection… », « Gérer les collections… » ; les deux dernières ouvrent la création et la gestion des collections sans passer par le dock.

Une ressource déjà publiée par l'utilisateur (lien fichier local → ressource conservé sur le poste, sinon même nom chez le même auteur) propose **« Mettre à jour dans… »** (nouvelle version, même identifiant d'algorithme) au lieu de « Ajouter à la collection… ».

### 6.4 Dialogue « Ajouter à la collection »

```
┌ Ajouter « Export B1 » à une collection ───────────────┐
│ Collection : [ Outils GoFiber (projet métier GOFIBER) ▾ ]│
│              [+ Nouvelle collection…]                   │
│ Nom de la ressource : [ Export B1            ]          │
│ Description         : [                      ]          │
│ Fichiers joints     : [ style/b1.qml  ✕ ] [+ Joindre]   │
│ Visible de : ayants droit GOFIBER · 2 contributeurs     │
│                          [ Annuler ]  [ Ajouter ]       │
└─────────────────────────────────────────────────────────┘
```

- La liste ne propose que les collections où l'utilisateur est propriétaire ou contributeur.
- « Visible de : … » rappelle qui verra la ressource avant de valider.
- **Nouvelle collection…** : nom, description, visibilité (moi seul / projet métier / personnes choisies / projet QGIS, les deux derniers combinables avec des lecteurs nommés), contributeurs (autocomplétion des personnes de la 2.1).
- Une ressource ajoutée à une deuxième collection n'est pas recopiée : c'est la même ressource (mêmes versions).

### 6.5 Gérer une collection (⚙ dans le dock)

- Propriétaire : renommer, description, visibilité et rattachements, lecteurs et contributeurs, retirer n'importe quelle ressource, supprimer la collection (confirmation qui dit que les ressources restent dans « Mes ressources »).
- Contributeur : voir les réglages, ajouter et retirer **ses** ressources, quitter la collection.
- Lecteur : voir.
- **Élargir la visibilité** d'une collection qui contient des ressources d'autres auteurs (contributeurs) : le propriétaire voit un avertissement nommant ces auteurs avant de valider ; les auteurs voient ensuite le badge « visibilité élargie » dans le dock et retirent leur ressource en un clic (décision 19).
- Réglages de visibilité : « Projet métier » grisé après la création (décision 18), case « Partager avec tous les ayants droit » modifiable.
- Pour chaque ressource : versions (date, auteur, empreinte courte), « Mettre à jour… » (auteur seul), « Retirer de la collection ».

### 6.6 Dock

Regroupement par collection (remplace les groupes « Projet QGIS ouvert / Projet métier / Partagées avec moi » de la spec Ressources § 8.2) :

```
┌ Ressources Constructel ─────────────────── ⟳ ┐
│ ▾ Catalogue Constructel                       │
│ ▾ Outils GoFiber  · projet métier GOFIBER  ⚙ │
│ ▾ Tracé Ixelles   · projet QGIS            ⚙ │
│ ▾ Mes brouillons  · moi seul               ⚙ │
│ ▾ Mes ressources hors collection              │
│ [+ Nouvelle collection]                       │
└───────────────────────────────────────────────┘
```

- Une collection rattachée au projet QGIS ouvert remonte en tête, juste sous le catalogue.
- Une ressource présente dans plusieurs collections apparaît dans chacune (même ligne, mêmes états, une seule entrée dans le fournisseur Processing).
- Confiance par version, états « à approuver », copie locale, hors connexion : inchangés (spec Ressources § 8.5, § 8.6 ; contrat lot 3 : comparer `updated_by_user_id` à `session_user_id`).

## 7. Découpage en lots (une PR chacun, mergée au fur et à mesure)

| Lot | Dépôt | Contenu | Dépend de |
|---|---|---|---|
| 0b | qgis_repo | Ce document | — |
| 3b | farois | Migration 629 : collections, membres, items, RLS, fonctions, retrait du partage par ressource de la 628, transfert/purge, audit, garde, rollback | 628 |
| S | qgis_repo | Spike jetable : accroche modeleur + éditeur de scripts sous 3.28 et 4.x ; rapport, aucun code gardé | — |
| 4 | qgis_repo | Lecture des ressources et collections visibles, dock par collection, confiance par version, base sans tables | 3b, lot 2 |
| 5a | qgis_repo | « Ajouter à la collection » / « Mettre à jour dans… » depuis le dock, la boîte à outils et l'Explorateur ; création de collection à la volée | 4 |
| 5b | qgis_repo | Gérer une collection (⚙), versions, quitter, supprimer | 5a |
| 5c | qgis_repo | Accroche modeleur + éditeur de scripts, selon le résultat du spike | S, 5a |
| 6 | qgis_repo | Inchangé (Check-in, aide à la migration `script:` → `constructel:`) | lot 2 |

Ordre de prod : 628 puis 629 avant toute publication du Bridge contenant le lot 4.

## 8. Laissé au constructeur

- Noms exacts des tables, colonnes, fonctions, codes `PRES_*` et événements d'audit.
- Mécanisme exact de lien fichier local → ressource publiée sur le poste.
- Forme exacte des dialogues (dans le respect des esquisses, de la feuille de style du Bridge et du 1366×768).
- Rendu des lecteurs nommés combinés à un rattachement projet dans le dialogue « Nouvelle collection ».

## 9. Choix faits pendant le cadrage (à vérifier par Simon)

- Une ressource peut être dans plusieurs collections ; sa visibilité est l'union.
- Pas de re-partage ; un contributeur n'ajoute que ses propres ressources.
- Retirer une ressource de toutes ses collections la rend privée ; supprimer une collection ne supprime aucune ressource.
- Lecteurs nommés possibles dans toute collection (combinables avec un rattachement projet), l'invariant projet métier primant.
- La 629 refuse de s'appliquer si le partage par ressource de la 628 porte des données.
- Fin de contribution (départ, retrait, perte de droits sur le projet métier) : les ressources du contributeur sont retirées de la collection.
- Au transfert d'un collaborateur qui part : ses ressources sont retirées des collections dont le successeur n'est ni propriétaire ni contributeur.
- Lecteur ou contributeur d'une collection rattachée à un projet métier : doit être ayant droit de ce projet (`PRES_NOT_ELIGIBLE`).
