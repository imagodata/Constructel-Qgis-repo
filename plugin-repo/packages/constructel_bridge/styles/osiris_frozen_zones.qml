<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering" hasScaleBasedVisibilityFlag="1" minScale="200000" maxScale="1" labelsEnabled="1">
  <!--
    osiris_frozen_zones.qml - Zones gelees OSIRIS, classees selon le temps
    restant avant la FIN DU GEL (decision Simon du 19/11/2026).
    Couches stylees (meme fichier, meme rendu) :
      - osiris.frozen_zones           (table, toutes les zones)
      - osiris.v_frozen_zones_actives (vue : fin >= now() - 30 j)
    Champs lus : start_date, end_date (TIMESTAMPTZ), presents dans les deux
    relations. Aucune colonne calculee de la vue (statut_gel, jours_restants)
    n'est utilisee : le meme rendu marche sur la table.

    Recalcule a chaque ouverture / rafraichissement : now() est evalue par QGIS.
    Une seule mesure, jours restants = day(age("end_date", now())) (negatif si
    expire), seuils en jours : 3 mois = 91, 12 mois = 365, 2 ans = 730.

    Classes (exclusives, chaque zone dans exactement une) :
      Gel a venir     start_date > now()                  hachures (prioritaire)
      Gel commence (parent : start_date passe, ou NULL) :
        fin < 3 mois    0 <= jours < 91                   vert clair
        fin 3-12 mois   91 <= jours < 365                 jaune
        fin 1-2 ans     365 <= jours < 730                orange
        fin > 2 ans     jours >= 730                      rouge fonce
        fin inconnue    end_date NULL                     violet clair, tirete
        expire          jours < 0                         gris clair, DECOCHE
    L'ancienne borne glissante « fin >= 1er janvier » (demande du 18/11) est
    retiree : l'expire, masque par defaut, tient en une classe grise limitee a
    1:50 000.
    Aucune etiquette (decision Simon du 19/11) : labelsEnabled="0", pas de
    bloc <labeling>.
    Test : tests/unit/test_osiris_styles_fields.py (champs, classes).
  -->
  <renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="0" forceraster="0">
    <!-- Rendu du 01/12/2026 (maquette validee par Simon) : remplace la
         description du rendu donnee en tete de fichier. Palette OSIRIS
         distincte de celle du reseau operateur : rouge #d62839 = gel, turquoise
         #00897b = chantier, gris #8a8a8a = couches secondaires ; aucune
         hachure. Test : tests/unit/test_osiris_styles_lisibles.py. -->
    <!-- Gel en cours : debut passe ou inconnu ET fin future ou inconnue.
         Gel a venir : debut futur. Gel expire : aucune regle, non dessine
         (ni etiquete). Etiquettes sous 1:5 000 seulement. -->
    <rules key="{fz-root}">
      <rule key="{fz-en-cours}" filter="coalesce(&quot;start_date&quot; &lt;= now(), true) AND coalesce(&quot;end_date&quot; &gt;= now(), true)" label="Gel en cours" symbol="0" description="Début passé ou inconnu, fin future ou inconnue : fond rouge 15 %, contour plein"/>
      <rule key="{fz-a-venir}" filter="coalesce(&quot;start_date&quot; &gt; now(), false)" label="Gel à venir" symbol="1" description="Début dans le futur : contour rouge en tirets, sans fond"/>
    </rules>
    <symbols>
      <!-- 0 : gel en cours - fond rouge 15 %, contour plein 0,8 mm -->
      <symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="214,40,57,38"/>
            <Option type="QString" name="joinstyle" value="bevel"/>
            <Option type="QString" name="offset" value="0,0"/>
            <Option type="QString" name="outline_color" value="214,40,57,255"/>
            <Option type="QString" name="outline_style" value="solid"/>
            <Option type="QString" name="outline_width" value="0.8"/>
            <Option type="QString" name="outline_width_unit" value="MM"/>
            <Option type="QString" name="style" value="solid"/>
          </Option>
        </layer>
      </symbol>
      <!-- 1 : gel a venir - sans fond, contour tirets 0,75 mm -->
      <symbol type="fill" name="1" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="214,40,57,0"/>
            <Option type="QString" name="joinstyle" value="bevel"/>
            <Option type="QString" name="offset" value="0,0"/>
            <Option type="QString" name="outline_color" value="214,40,57,255"/>
            <Option type="QString" name="outline_style" value="dash"/>
            <Option type="QString" name="outline_width" value="0.75"/>
            <Option type="QString" name="outline_width_unit" value="MM"/>
            <Option type="QString" name="style" value="no"/>
          </Option>
        </layer>
      </symbol>
    </symbols>
  </renderer-v2>
  <labeling type="rule-based">
    <rules key="{fz-lbl-root}">
      <rule key="{fz-lbl-en-cours}" description="Gel en cours : date de fin" filter="coalesce(&quot;start_date&quot; &lt;= now(), true) AND coalesce(&quot;end_date&quot; &gt;= now(), true)" scalemindenom="1" scalemaxdenom="5000">
        <settings calloutType="simple">
          <text-style fieldName="coalesce('gel jusqu’au ' || format_date(&quot;end_date&quot;, 'MM/yyyy'), 'gel, fin inconnue')" isExpression="1" fontFamily="Arial" namedStyle="" fontSize="8" fontSizeUnit="Point" fontWeight="50" fontItalic="0" fontUnderline="0" fontStrikeout="0" fontLetterSpacing="0" fontWordSpacing="0" fontKerning="1" capitalization="0" textColor="214,40,57,255" textOpacity="1" blendMode="0" multilineHeight="1" useSubstitutions="0" allowHtml="0" textOrientation="horizontal" previewBkgrdColor="255,255,255,255">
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
      <rule key="{fz-lbl-a-venir}" description="Gel à venir : date de début" filter="coalesce(&quot;start_date&quot; &gt; now(), false)" scalemindenom="1" scalemaxdenom="5000">
        <settings calloutType="simple">
          <text-style fieldName="'gel à venir · ' || format_date(&quot;start_date&quot;, 'MM/yyyy')" isExpression="1" fontFamily="Arial" namedStyle="" fontSize="8" fontSizeUnit="Point" fontWeight="50" fontItalic="0" fontUnderline="0" fontStrikeout="0" fontLetterSpacing="0" fontWordSpacing="0" fontKerning="1" capitalization="0" textColor="214,40,57,255" textOpacity="1" blendMode="0" multilineHeight="1" useSubstitutions="0" allowHtml="0" textOrientation="horizontal" previewBkgrdColor="255,255,255,255">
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
</qgis>
