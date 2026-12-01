<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="1">
  <!--
    osiris_worksites.qml - Style QGIS pour tous les chantiers OSIRIS
    Couche source: osiris.worksites

    Categorise par procedure, sur les codes reellement importes d'OSIRIS
    (A, E, PCA, CA, AVIS ; constat prod du 18/11/2026). Libelles : docs/integrations/OSIRIS_BRUSSELS.md §4.1-4.2.
    AVIS n'y est pas documente : libelle = code brut (a confirmer).
    Les anciennes categories OSIRIS / OSIRIS_LIGHT / URGENCE etaient le
    vocabulaire des dossiers Farois (chantier.*), jamais present ici.
    Aucune etiquette (decision Simon du 19/11/2026) : labelsEnabled="0".

    Rendu par regles (PR #1361, demande Simon du 18/11/2026) :
      - groupe « Procédure » : une regle par code (A, E, PCA, CA, AVIS) et une
        regle ELSE « Autre / non renseigné », un symbole distinct par regle.
        Le groupe isole le ELSE : il ne se compare qu'a ses soeurs, donc un
        chantier P1 garde son remplissage de procedure ;
      - regle « Urgent (P1) », soeur du groupe donc NON exclusive :
        "urgence" = 'P1' (14 643 en prod), contour rouge epais sans
        remplissage, dessine AU-DESSUS des remplissages (niveaux de symboles
        actifs : remplissages pass=0, contour P1 pass=1). P2 (18) et NULL
        restent sans contour. Visible dans la legende.
    Champs lus : procedure, urgence -> uniquement osiris.worksites
    (tests/unit/test_osiris_styles_fields.py).
  -->
  <renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="0" forceraster="0">
    <!-- Rendu du 01/12/2026 (maquette validee par Simon) : remplace la
         description du rendu donnee en tete de fichier. Palette OSIRIS
         distincte de celle du reseau operateur : rouge #d62839 = gel, turquoise
         #00897b = chantier, gris #8a8a8a = couches secondaires ; aucune
         hachure. Test : tests/unit/test_osiris_styles_lisibles.py. -->
    <!-- Periode d'apres les dates autorisees (auto_*), sinon programmees
         (pgm_*), comparees a la date du jour to_date(now()) (colonnes DATE).
         En cours / A venir hors P1 ; Urgent P1 : meme periode, contour
         1,2 mm. Termine (fin passee) : non dessine. La procedure n'est plus
         une couleur : elle passe en etiquette sous 1:5 000. -->
    <rules key="{ws-root}">
      <rule key="{ws-en-cours}" filter="coalesce(coalesce(&quot;auto_start_date&quot;, &quot;pgm_start_date&quot;) &lt;= to_date(now()), true) AND coalesce(coalesce(&quot;auto_end_date&quot;, &quot;pgm_end_date&quot;) &gt;= to_date(now()), true) AND NOT coalesce(&quot;urgence&quot; = 'P1', false)" label="En cours" symbol="0" description="Début passé ou inconnu, fin future ou inconnue : fond turquoise 10 %"/>
      <rule key="{ws-a-venir}" filter="coalesce(coalesce(&quot;auto_start_date&quot;, &quot;pgm_start_date&quot;) &gt; to_date(now()), false) AND NOT coalesce(&quot;urgence&quot; = 'P1', false)" label="À venir" symbol="1" description="Début dans le futur : contour turquoise en tirets, sans fond"/>
      <rule key="{ws-urgent-p1}" filter="&quot;urgence&quot; = 'P1'" label="Urgent P1" description="Chantier urgent P1 : même période, contour 1,2 mm">
        <rule key="{ws-p1-en-cours}" filter="coalesce(coalesce(&quot;auto_start_date&quot;, &quot;pgm_start_date&quot;) &lt;= to_date(now()), true) AND coalesce(coalesce(&quot;auto_end_date&quot;, &quot;pgm_end_date&quot;) &gt;= to_date(now()), true)" label="en cours" symbol="2"/>
        <rule key="{ws-p1-a-venir}" filter="coalesce(coalesce(&quot;auto_start_date&quot;, &quot;pgm_start_date&quot;) &gt; to_date(now()), false)" label="à venir" symbol="3"/>
      </rule>
    </rules>
    <symbols>
      <!-- 0 : en cours - fond turquoise 10 %, contour 0,6 mm -->
      <symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="0,137,123,26"/>
            <Option type="QString" name="joinstyle" value="bevel"/>
            <Option type="QString" name="offset" value="0,0"/>
            <Option type="QString" name="outline_color" value="0,137,123,255"/>
            <Option type="QString" name="outline_style" value="solid"/>
            <Option type="QString" name="outline_width" value="0.6"/>
            <Option type="QString" name="outline_width_unit" value="MM"/>
            <Option type="QString" name="style" value="solid"/>
          </Option>
        </layer>
      </symbol>
      <!-- 1 : a venir - sans fond, contour tirets 0,6 mm -->
      <symbol type="fill" name="1" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="0,137,123,0"/>
            <Option type="QString" name="joinstyle" value="bevel"/>
            <Option type="QString" name="offset" value="0,0"/>
            <Option type="QString" name="outline_color" value="0,137,123,255"/>
            <Option type="QString" name="outline_style" value="dash"/>
            <Option type="QString" name="outline_width" value="0.6"/>
            <Option type="QString" name="outline_width_unit" value="MM"/>
            <Option type="QString" name="style" value="no"/>
          </Option>
        </layer>
      </symbol>
      <!-- 2 : urgent P1 en cours - fond turquoise 10 %, contour 1,2 mm -->
      <symbol type="fill" name="2" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="0,137,123,26"/>
            <Option type="QString" name="joinstyle" value="bevel"/>
            <Option type="QString" name="offset" value="0,0"/>
            <Option type="QString" name="outline_color" value="0,137,123,255"/>
            <Option type="QString" name="outline_style" value="solid"/>
            <Option type="QString" name="outline_width" value="1.2"/>
            <Option type="QString" name="outline_width_unit" value="MM"/>
            <Option type="QString" name="style" value="solid"/>
          </Option>
        </layer>
      </symbol>
      <!-- 3 : urgent P1 a venir - sans fond, contour tirets 1,2 mm -->
      <symbol type="fill" name="3" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="0,137,123,0"/>
            <Option type="QString" name="joinstyle" value="bevel"/>
            <Option type="QString" name="offset" value="0,0"/>
            <Option type="QString" name="outline_color" value="0,137,123,255"/>
            <Option type="QString" name="outline_style" value="dash"/>
            <Option type="QString" name="outline_width" value="1.2"/>
            <Option type="QString" name="outline_width_unit" value="MM"/>
            <Option type="QString" name="style" value="no"/>
          </Option>
        </layer>
      </symbol>
    </symbols>
  </renderer-v2>
  <labeling type="rule-based">
    <rules key="{ws-lbl-root}">
      <rule key="{ws-lbl-chantier}" description="Procédure · impétrant, puis début → fin" filter="coalesce(coalesce(&quot;auto_end_date&quot;, &quot;pgm_end_date&quot;) &gt;= to_date(now()), true)" scalemindenom="1" scalemaxdenom="5000">
        <settings calloutType="simple">
          <text-style fieldName="with_variable('d_start', coalesce(&quot;auto_start_date&quot;, &quot;pgm_start_date&quot;), with_variable('d_end', coalesce(&quot;auto_end_date&quot;, &quot;pgm_end_date&quot;), coalesce(&quot;procedure&quot;, '?') || ' · ' || coalesce(&quot;imp_fr&quot;, '?') || if(@d_start IS NULL AND @d_end IS NULL, '', char(10) || coalesce(format_date(@d_start, 'dd/MM'), '?') || ' → ' || coalesce(format_date(@d_end, 'dd/MM'), '?'))))" isExpression="1" fontFamily="Arial" namedStyle="" fontSize="8" fontSizeUnit="Point" fontWeight="50" fontItalic="0" fontUnderline="0" fontStrikeout="0" fontLetterSpacing="0" fontWordSpacing="0" fontKerning="1" capitalization="0" textColor="0,137,123,255" textOpacity="1" blendMode="0" multilineHeight="1" useSubstitutions="0" allowHtml="0" textOrientation="horizontal" previewBkgrdColor="255,255,255,255">
            <text-buffer bufferDraw="1" bufferSize="1" bufferSizeUnits="MM" bufferColor="255,255,255,255" bufferOpacity="0.85" bufferNoFill="0" bufferJoinStyle="128" bufferBlendMode="0"/>
            <text-mask maskEnabled="0"/>
            <background shapeDraw="0"/>
            <shadow shadowDraw="0"/>
            <dd_properties>
              <Option type="Map">
                <Option type="QString" name="name" value=""/>
                <Option name="properties"/>
                <Option type="QString" name="type" value="collection"/>
              </Option>
            </dd_properties>
            <substitutions/>
          </text-style>
          <text-format wrapChar="" autoWrapLength="0" multilineAlign="1" formatNumbers="0" decimals="0" plussign="0" addDirectionSymbol="0"/>
          <placement placement="1" centroidInside="1" centroidWhole="0" quadOffset="4" fitInPolygonOnly="0" dist="0" distUnits="MM" xOffset="0" yOffset="0" offsetUnits="MM" rotationAngle="0" priority="5" overlapHandling="PreventOverlap" allowDegraded="0"/>
          <rendering drawLabels="1" scaleVisibility="0" obstacle="0" obstacleFactor="1" obstacleType="1" labelPerPart="0" mergeLines="0" minFeatureSize="0" limitNumLabels="0" maxNumLabels="2000" fontLimitPixelSize="0" upsidedownLabels="0" displayAll="0" zIndex="0" unplacedVisibility="0"/>
          <dd_properties>
            <Option type="Map">
              <Option type="QString" name="name" value=""/>
              <Option name="properties"/>
              <Option type="QString" name="type" value="collection"/>
            </Option>
          </dd_properties>
        </settings>
      </rule>
    </rules>
  </labeling>

  <!-- Visibilite par echelle : portee par les attributs de <qgis>
       (hasScaleBasedVisibilityFlag / minScale / maxScale), forme ecrite et lue
       par QGIS. L'ancien element <rendering minScale="100000"/> etait ignore :
       les ~118 000 chantiers s'affichaient a toutes les echelles. Seuil
       inchange : visible a partir de 1:100 000. -->
</qgis>
