# Bridge 2.5.1 — profil de performance adapté au poste

La gestion est accessible depuis **Base de données → Constructel Bridge →
Profil de performance**, le menu du bouton Bridge, et le bas de l'accueil.
Elle fonctionne hors connexion, sans installer Farois sur Windows. Ouvrir le
dialogue ne change aucun réglage. L'application ou la restauration demande un
clic explicite ; aucun profil n'est imposé au démarrage ou à la connexion.

## Détection et recommandation

Le dialogue affiche la RAM physique totale et le nombre de processeurs
logiques disponibles, puis le profil recommandé et les plafonds prévus.
La recommandation ne varie pas selon les applications ouvertes ou la RAM libre.
Le choix manuel permet d'utiliser un autre palier.

| RAM physique détectée | Profil recommandé | Cache de lignes | Threads QGIS au plus |
|---|---|---:|---:|
| Jusqu'à 10 GiB, dont les postes vendus pour 8 Go | Léger | 1 000 | 2 |
| Plus de 10 et jusqu'à 20 GiB, dont les postes de 16 Go | Équilibré | 5 000 | 4 |
| Plus de 20 GiB, dont les postes de 32 Go et plus | Confort | 10 000 | 8 |
| RAM inconnue | Léger, recommandation prudente signalée | 1 000 | 2 |

Le plafond de threads est également borné au nombre de CPU détectés ; QGIS
impose lui-même un minimum de deux pour éviter certains blocages Qt et normalise
le cas d'un CPU unique. Un nombre de CPU inconnu utilise un plafond prudent de
2, sans afficher de matériel inventé. Un plafond manuel existant plus bas est
respecté, pour le cache comme pour les threads.

La sonde utilise `GlobalMemoryStatusEx` via `ctypes` sous Windows ; sous Linux,
`os.sysconf` avec repli sur `/proc/meminfo`. Le nombre de CPU vient de
`os.cpu_count`, borné à l'affinité disponible lorsque cette API existe. Aucun
programme externe, module additionnel, accès réseau ou télémétrie n'est utilisé.
Ni GPU, ni GDAL, ni mémoire virtuelle ne sont ajustés automatiquement.

## Préférences locales QGIS

Trois clés natives seulement sont gérées :

- `qgis/attributeTableBehavior=ShowVisible` : ouvrir les tables sur les objets
  visibles dans la carte ;
- `qgis/attributeTableRowCache` : plafond du palier choisi ; `0` signifie
  « tout », et devient donc un plafond positif ;
- `qgis/max_threads` : plafond du palier, également appliqué immédiatement via
  `QgsApplication.setMaxThreads` au pool global QGIS.

Fermer puis rouvrir les tables déjà ouvertes pour utiliser leurs nouveaux
réglages. Le pool global concerne aussi certains traitements Processing.
Moins de travail simultané peut réduire les pics de mémoire, au prix d'un
traitement plus lent. Le rendu parallèle déjà désactivé et le cache de rendu
ne sont pas modifiés. Aucun plafond absolu de RAM n'est garanti.

Les clés sont vérifiées dans les sources QGIS 3.44 :
[options des tables](https://github.com/qgis/QGIS/blob/final-3_44_0/src/app/options/qgsoptions.cpp),
[consommateur du cache](https://github.com/qgis/QGIS/blob/final-3_44_0/src/gui/attributetable/qgsdualview.cpp),
[plafond au démarrage](https://github.com/qgis/QGIS/blob/final-3_44_0/src/app/main.cpp),
[API des threads](https://api.qgis.org/api/3.44/classQgsApplication.html).

## Affichage du projet ouvert

| Couches connues | Léger | Équilibré |
|---|---|---|
| Structures, zones de distribution et de branchement | Jusqu'au 1:25 000 | Jusqu'au 1:50 000 |
| Câbles, fourreaux, segments de tranchée | Jusqu'au 1:10 000 | Jusqu'au 1:25 000 |
| Sous-fourreaux | Jusqu'au 1:2 500, décochés | Jusqu'au 1:5 000, décochés |
| Demand points | Jusqu'au 1:2 500, décochés | Jusqu'au 1:5 000, case initiale conservée |
| Vues de revue de segments et liens Beon | Jusqu'au 1:10 000, décochées | Jusqu'au 1:25 000, décochées |
| OSIRIS connu, y compris les vues des logins communs | Jusqu'au 1:10 000, décoché | Jusqu'au 1:25 000, décoché |

Les MRO et POP gardent leur affichage d'orientation. Recocher les couches utiles
pour travailler dessus. Les couches sont identifiées par fournisseur
PostgreSQL et schéma/table, jamais par leur nom affiché ou traduit. Les schémas
opérateurs sont ceux du registre Bridge et de l'identité du projet.

Chaque palier est calculé depuis l'affichage **initial**, mémorisé à la première
activation : une restriction initiale plus fine est conservée ; une plage
initiale incompatible est laissée intacte. Léger → Équilibré peut donc élargir
les échelles dans les limites initiales. Confort restaure l'affichage initial
des couches déjà suivies, sans activer une couche initialement décochée, et
laisse les couches nouvellement ajoutées intactes. L'instantané initial reste
conservé pour les transitions suivantes, jusqu'à la restauration explicite.

Choisir un profil ou restaurer remplace les ajustements manuels d'échelle et
de visibilité faits depuis l'activation. L'opération refuse avant modification
si une couche concernée est en cours d'édition. Sources, filtres SQL, géométries,
attributs, droits, accrochage et identités ne sont pas modifiés ; l'édition garde
sa précision. Réappliquer explicitement après avoir ajouté d'autres couches.

## Persistance, restauration et erreurs

L'instantané initial conserve la présence et la valeur des trois préférences,
le plafond de threads en cours, les échelles des couches et les cases de chaque
nœud de couche, y compris les doublons. Les plafonds posés par le Bridge sont
identifiés séparément des plafonds manuels pour permettre le changement de
palier sans écraser un choix manuel plus bas.

**Restaurer les réglages précédents** rétablit les préférences du poste et
l'affichage du projet ouvert. Les clés initialement absentes sont retirées.
Les couches utilisent la propriété compatible `farois/low_memory/v1`, pour
restaurer un projet déjà préparé par le helper manuel Farois sans ce paquet.

Enregistrer le projet, de préférence sous un nom distinct, pour conserver la
restauration après réouverture. Aucun fichier n'est sauvegardé ou publié par
l'action. Les autres projets enregistrés gardent leur affichage propre ; il
faut les ouvrir pour le restaurer. Les préférences du poste persistent pour
les autres projets et après désactivation du plugin. Restaurer avant de le
désinstaller si l'on souhaite retrouver les valeurs antérieures.

Sur exception Python pendant l'application ou la restauration, une compensation
essaie de remettre préférences, threads et affichage dans leur état immédiatement
antérieur, y compris l'état « projet modifié ». Un échec de compensation est
signalé explicitement. Les API QGIS ne fournissent pas une transaction de
fichier de préférences ; une panne persistante de disque ne peut pas être
rendue atomique par le plugin. Les instantanés initiaux ne sont jamais remplacés
par une réapplication.

## Enregistrement des couches et validation

Ces réglages peuvent réduire le travail côté client, mais ils n'accélèrent pas
les calculs de triggers, les politiques RLS ou les attentes de verrou exécutés
sur le serveur PostgreSQL lors de l'enregistrement. Une lenteur principalement
au commit demande une mesure serveur distincte. Aucun gain RAM ou temps de
commit Windows n'est annoncé sans recette sur un vrai poste.

Les tests couvrent les sondes Windows 8/16/32 Go et échec d'API, le repli Linux,
les CPU, les overrides et limites manuelles, les transitions entre paliers,
les erreurs partielles et les refus d'édition. La recette native
`scripts/qgis_performance_smoke.py`, sous QGIS 3.44.16/Qt5 et 4.5.0/Qt6, vérifie
les clics, le filtre natif et le cache réel `QgsDualView`, la géométrie/source
inchangée et un projet sauvegardé puis rouvert, dans un profil jetable.

La candidate 2.5.1 repose sur `main` 1feb985, qui contient déjà le filtre OSIRIS
2.5.0. Si le dépôt distribue encore 2.4.2, la candidate contient aussi ces
changements amont et leurs conditions de compatibilité décrites au changelog.
Construire le ZIP ne publie pas le paquet ni l'index du dépôt VPS.
