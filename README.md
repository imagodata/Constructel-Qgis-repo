# Dépôt QGIS Privé - Constructel

Dépôt privé de plugins QGIS et de ressources partagées, accessible **uniquement depuis le réseau interne Constructel**.

## Informations réseau

| Paramètre | Valeur |
|---|---|
| **Serveur** | `192.168.160.31` (wyre) |
| **Réseau autorisé** | `192.168.160.0/24` |
| **Port** | `9080` |
| **URL Plugin Repo** | `http://192.168.160.31:9080/plugin-repo/plugins.xml` |
| **URL Resource Sharing (HTTP/ZIP)** | `http://192.168.160.31:9080/resource-repo/` |
| **URL Resource Sharing (git, lecture seule)** | `http://192.168.160.31:9080/git/` (clone/pull ; push refusé) |

> Si un DNS interne est configuré, remplacez l'IP par `gis-server.constructel.lan`.

## Structure

```
qgis_repo/
├── plugin-repo/                 # Dépôt de plugins QGIS
│   ├── plugins.xml              # Généré automatiquement
│   └── packages/                # Fichiers ZIP des plugins
├── resource-repo/               # Dépôt QGIS Resource Sharing
│   ├── metadata.ini             # Registre des collections
│   └── collections/
│       └── constructel_sketches/  # Collection Constructel
│           ├── symbol/          # Symboles XML
│           ├── svg/             # Fichiers SVG
│           ├── style/           # Styles QML
│           ├── image/           # Images raster
│           ├── processing/      # Scripts Processing
│           ├── models/          # Modèles Processing (.model3)
│           └── preview/         # Aperçus
├── scripts/                     # Scripts d'administration
├── serve.py                     # Serveur HTTP (filtrage IP intégré)
└── nginx.conf                   # Config Nginx (production)
```

## Sécurité réseau

L'accès est restreint au réseau Constructel `192.168.160.0/24` :
- **serve.py** : filtrage IP applicatif (403 Forbidden pour les IP hors réseau)
- **nginx.conf** : directives `allow`/`deny` au niveau du serveur web

Pour ajouter d'autres sous-réseaux Constructel :
```bash
# serve.py
python3 serve.py --allowed-networks 192.168.160.0/24 10.10.0.0/16

# nginx.conf : ajouter une ligne "allow X.X.X.X/XX;" avant "deny all;"
```

## Démarrage rapide

### 1. Ajouter un plugin au dépôt

```bash
./scripts/add_plugin.sh /chemin/vers/MonPlugin.1.0.zip --base-url http://192.168.160.31:8080

# Ou manuellement :
cp MonPlugin.1.0.zip plugin-repo/packages/
python3 scripts/update_plugin_repo.py --base-url http://192.168.160.31:8080
```

### 2. Ajouter des ressources partagées (côté serveur)

1. Placez vos fichiers dans `resource-repo/collections/<nom_collection>/` (symbol/, svg/, style/, etc.)
2. Ajoutez la collection dans `resource-repo/metadata.ini`
3. Générez les ZIPs :
   ```bash
   ./scripts/build_resource_zips.sh
   ```

### 3. Publier une collection : admin seulement, sur le serveur

**Depuis le 21/12/2026 (revue sécurité IT), aucun poste ne peut plus publier.**
Le port **9082** (git smart HTTP avec `push` sans authentification) est
fermé, le chemin `/git/` du port 9080 est en lecture seule (clone/pull) et
`resource-repo.git/config` fixe `http.receivepack = false`. Un push par HTTP
reçoit un 403. Le conteneur monte `resource-repo/` et `resource-repo.git/`
en lecture seule.

La publication se fait uniquement par l'admin, connecté au serveur, dans le
checkout (`~/projects/qgis_repo`) :

- **Voie A (catalogue versionné)** : la collection passe par une PR de ce
  dépôt, puis l'admin applique les fichiers sur le serveur et régénère les
  ZIP avec `./scripts/build_resource_zips.sh` (étape 2 ci-dessus).
- **Voie B (dépôt nu local)** : depuis le serveur,
  `./scripts/publish_collection.sh /chemin/ma_collection nom_collection`
  pousse dans `resource-repo.git` par chemin local ; le hook `post-receive`
  rafraîchit `resource-repo/` et reconstruit les ZIP. Un push local n'est pas
  concerné par `http.receivepack`. `./scripts/sync_bare_from_worktree.sh`
  réaligne le dépôt nu sur `resource-repo/` après une modification directe.

> **Note :** `metadata.ini` doit être mis à jour manuellement pour
> référencer les nouvelles collections — le hook ne le fait pas
> automatiquement.

L'extension FilterMate (`favorites_sharing`) peut encore cloner et tirer
depuis `http://192.168.160.31:9080/git/`, mais son bouton de publication
échoue désormais (push refusé).

### 4. Lancer le serveur

**Développement / petite équipe :**
```bash
python3 serve.py --port 8080
```

**Production (Nginx) :**
```bash
sudo cp nginx.conf /etc/nginx/sites-available/qgis-repo
sudo ln -s /etc/nginx/sites-available/qgis-repo /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Le push git n'est plus servi (ni par `nginx.conf`, ni par `serve.py`, ni par
le conteneur) : ne pas le rétablir sans authentification ni décision de l'IT.

**Service systemd (démarrage automatique) :**
```bash
sudo cp qgis-repo.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now qgis-repo
```

## Configuration côté QGIS (pour les utilisateurs)

### Dépôt de plugins

1. QGIS > Extensions > Installer/Gérer les extensions > **Paramètres**
2. Cliquer **Ajouter...** sous "Dépôts d'extensions"
3. Nom : `Plugins Constructel`
4. URL : `http://192.168.160.31:9080/plugin-repo/plugins.xml`

### Extensions recommandées par Bridge

Le catalogue du Check-in et du Diagnostic dépend de la version de QGIS.
Sous QGIS 4, **GeoCoding** remplace Nominatim Locator Filter et **Street View**
remplace StreetView Pro. FilterMate, QField Sync et Plugin Reloader restent
proposés. Sous QGIS 3, le catalogue existant est conservé.

Compatibilité déclarée par le dépôt officiel, vérifiée le 11/12/2026 :
[GeoCoding 2.20](https://plugins.qgis.org/plugins/GeoCoding/) et
[Street View 4.4](https://plugins.qgis.org/plugins/StreetView/) acceptent QGIS
jusqu'à 4.99. [Resource Sharing 1.2.0](https://plugins.qgis.org/plugins/qgis_resource_sharing/)
reste limité à QGIS 3.99 ; il n'est plus proposé ni configuré sous QGIS 4.

Les collections Processing sont disponibles dans **Bridge > Ressources
Constructel**. Le Bridge charge les styles des couches FTTH depuis la base.
Cela ne remplace pas tout Resource Sharing : les collections SVG, QML et
modèles de mise en page doivent être importées manuellement sous QGIS 4.
Les anciennes extensions installées ne sont pas supprimées automatiquement.

### Publication de scripts par les utilisateurs : suspendue (Bridge 2.5.4)

Depuis la revue sécurité IT du 21/12/2026, les postes ne publient plus de
scripts ni de modèles Processing et ne les partagent plus. Le Bridge 2.5.4
masque les entrées de publication derrière l'interrupteur
`PUBLICATION_SUSPENDUE` (`plugin-repo/packages/constructel_bridge/bridge_publication.py`).
La base Farois retire les mêmes droits (migration 670) : une version plus
ancienne qui afficherait encore un menu reçoit un refus. Restent possibles :
lancer les ressources approuvées, la boîte de confiance, supprimer ses propres
ressources, les retirer d'une collection, retirer des membres, quitter ou
supprimer une collection. Les scripts validés sont distribués par l'IT.

### Étiquettes des câbles portées par le style Câbles (Bridge 2.5.6)

Depuis la migration Farois 690, l'étiquette groupée des câbles (une par groupe
de câbles superposés, « nom (NFO) · statut », 4 lignes puis « +K autres ») est
portée par le **style de la couche Câbles** : rien d'autre à charger ni à
cocher. Les câbles sont visibles jusqu'au 1:2 500, leurs étiquettes jusqu'au
1:1 000. L'expression passe par `@layer` : le nom de la couche, suffixé ou non
(« Cables · Orange »), n'y joue aucun rôle.

Le Bridge 2.5.6 n'ajoute plus la couche « Étiquettes câbles »
(`<op>.v_cable_labels`) que la 2.5.5 mettait dans le groupe Référence. Une
telle couche déjà enregistrée dans un projet n'est ni retirée ni modifiée par
le Bridge : tant qu'elle reste cochée, les étiquettes s'affichent en double
jusqu'au 1:1 000. Geste conseillé : clic droit sur « Étiquettes câbles » dans
le groupe Référence, **Supprimer la couche**, puis enregistrer le projet. Le
groupe Référence reste replié et décoché à sa création seulement.

### Légende dans la langue choisie (Bridge 2.5.7)

Au changement de langue (FR · EN · PT) et à la connexion, le Bridge traduit
aussi les libellés de la légende : règles et catégories du rendu des dix
couches d'un opérateur, des zones gelées et des chantiers OSIRIS. Une règle est
reconnue par son libellé (table
`plugin-repo/packages/constructel_bridge/i18n/legend_translations.py`) et par la
table PostgreSQL de la couche, jamais par son nom : les filtres, les valeurs,
les symboles et les cases cochées ne changent pas, et un libellé qui n'est pas
dans la table reste tel quel. Après le premier passage, FR puis PT puis FR
redonne exactement la même légende.

Le Bridge ne réenregistre jamais les styles de la base
(`public.layer_styles`) : la traduction vit dans le projet. Conséquence pour
les administrateurs : « Enregistrer comme style par défaut dans la base »
depuis QGIS enregistre les libellés dans la langue courante du Bridge ; le
faire en français. Un libellé ajouté ou renommé dans un style Farois doit être
ajouté à la table, sinon il s'affiche tel qu'en base dans les trois langues.

### Fond de plan automatique (Bridge 2.5.8)

Dans l'écran de chargement (Options > Fonds de carte), le fond **Automatique**
est pré-coché : **NGI Topo gris** (IGN belge, tout le pays) à toutes les
échelles, et **UrbIS FR gris** par-dessus du 1:1 au 1:5 000 inclus (Bruxelles
seulement : hors de la Région, UrbIS n'affiche rien et le NGI reste visible).
Le groupe Basemaps contient deux couches, « UrbIS FR Gray (1:5 000) » au-dessus
de « NGI Topo Gray », avec la visibilité par échelle réglée sur les couches.
Les autres fonds (UrbIS couleur ou gris seul, OpenStreetMap, Google, CartoDB…)
restent proposés, décochés ; un choix fait dans la fenêtre prime sur le
défaut. Recharger ne crée aucun doublon, une couche déjà présente n'est pas
retouchée, une couche retirée est remise à sa place.

Les styles embarqués `cables`, `ducts`, `zone_mro`, `zone_pop` et
`zone_distribution` suivent la migration Farois 691 : câbles visibles jusqu'au
1:6 000, fourreaux de drop jusqu'au 1:1 000, zones MRO et distribution en
symbole unique, seule la zone POP est remplie par statut.

### Styles de repli (Bridge 2.5.9)

Les styles embarqués `trench_segments`, `zone_drop` et `zone_pop` suivent les
migrations Farois 692, 693 et 696 : segments de drop visibles jusqu'au 1:1 000,
zones de drop par statut, zone POP partiellement livrée en bleu. Ils ne
servent que lorsque la base ne fournit pas de style.

### Styles de repli (Bridge 2.5.10)

Les neuf styles `osiris_*`, `structures`, `subducts`, `demand_points` et
`docs_v_element_documents_list` sont à leur tour identiques à Farois `main` :
chaque style embarqué qui a un équivalent dans Farois lui est désormais égal.
Les styles `wfs_*` sont propres au plugin.

### Resource Sharing (QGIS 3)

1. Installer le plugin **QGIS Resource Sharing** depuis le dépôt officiel
2. Extensions > Resource Sharing > **Open Resource Sharing**
3. Onglet **Settings** > **Add Repository**
4. Nom : `Ressources Constructel`
5. URL : `http://192.168.160.31:9080/resource-repo/`

## Format du catalogue (Bridge)

Le panneau Ressources de Constructel Bridge lit ce même catalogue. Le format
reste compatible avec Resource Sharing (`metadata.ini` + `collections/<id>.zip`).
Trois clés s'ajoutent aux sections de `metadata.ini` :

| Clé | Obligatoire | Contenu |
|---|---|---|
| `version` | pour une collection Processing | `X.Y.Z` |
| `sha256` | pour une collection Processing | empreinte du contenu (ci-dessous) |
| `projets` | non | codes de projets métier séparés par des virgules (ex. `GOFIBER`). Filtre d'affichage seulement : les droits restent dans la base |

Une collection Processing est une collection dont la liste autorisée
(`ALLOWLISTS` dans `resource-repo/package_collection.py`) contient un
`processing/*.py` ou un `models/*.model3`.

**Empreinte `sha256`** : on prend les chemins relatifs des fichiers de la
collection, en notation POSIX, triés. Pour chaque fichier, on ajoute au
condensat SHA-256, dans cet ordre : le chemin en UTF-8, un octet `\0`, la
taille en octets écrite en décimal, un octet `\0`, puis les octets du fichier.
L'empreinte est la valeur hexadécimale du condensat. Elle porte sur le contenu
et non sur le zip, que le hook post-receive reconstruit à chaque push avec
d'autres horodatages. Le Bridge la recalcule sur le contenu du zip téléchargé.

Après toute modification d'une collection Processing :

```bash
cd resource-repo
python3 package_collection.py --update-sha <collection>   # réécrit sha256= et vérifie
python3 -m pytest -q tests                                # cliquets du catalogue
```

Un fichier ajouté dans une collection doit aussi être ajouté à sa liste
autorisée. Sinon le serveur l'embarque dans le zip et l'empreinte ne
correspond plus : le cliquet `test_fichier_hors_liste_autorisee_signale`
échoue.

## Variables d'environnement

| Variable | Description | Défaut |
|----------|-------------|--------|
| `QGIS_REPO_BASE_URL` | URL de base du serveur | `http://192.168.160.31:8080` |


### Permissions Farois (migrations 667 et 668)

Farois > Administration > Plugins QGIS permet de regler, par role, l’acces
au plugin Farois, la lecture de l’historique, l’annulation de ses propres
changements et l’annulation des autres utilisateurs selon les permissions API.
Les droits ne donnent aucun scope operateur, MRO ou POP supplementaire.

Le plugin Farois 2.5.3 lit l’identite PostgreSQL verifiee a la connexion.
Avec 667, un compte commun sans identite nominative ou un role desactive
ne peut pas connecter le plugin. Sur un ancien serveur sans 667, le
comportement de connexion precedent est conserve.

Historique 0.3.5 synchronise sa session humaine Farois avec la connexion
nominative Bridge, sans nouvelle saisie et avec identités PostgreSQL/API
comparées. Les permissions `/history/permissions` autorisent les changements
des autres ; 668 permet de les déléguer aux rôles humains prévus. Aucun droit
métier ou scope n’est ajouté ; FORCE reste réservé à ADMIN. Une déconnexion
ou un changement de compte Bridge invalide l’ancien accès. Sans Bridge,
la connexion Farois autonome reste disponible. Les annulations propres par
PostgreSQL conservent leurs contrôles et aucune ancienne API n’est un repli.

Les changements de droits sont revus par le serveur a chaque annulation ;
les boutons affiches avant une revocation peuvent devenir caducs et la
requete sera refusee. Reconnecter Farois ou actualiser l’historique permet
de mettre a jour l’affichage. Les ZIP doivent etre installes sur les postes ;
la creation de ces archives ne les publie pas dans le depot QGIS.
