<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="0">
  <!--
    osiris_deviations.qml - Lignes de deviation routiere OSIRIS
    Couche source: osiris.deviations
    Style: lignes jaune-orange epaisses pointillees
  -->
  <renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">
    <!-- Rendu du 01/12/2026 (maquette validee par Simon) : remplace la
         description du rendu donnee en tete de fichier. Palette OSIRIS
         distincte de celle du reseau operateur : rouge #d62839 = gel, turquoise
         #00897b = chantier, gris #8a8a8a = couches secondaires ; aucune
         hachure. Test : tests/unit/test_osiris_styles_lisibles.py. -->
    <!-- Couche secondaire : trait gris fin en tirets. -->
    <symbols>
      <!-- 0 : trait gris 0,3 mm en tirets -->
      <symbol type="line" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleLine" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="capstyle" value="flat"/>
            <Option type="QString" name="joinstyle" value="round"/>
            <Option type="QString" name="line_color" value="138,138,138,255"/>
            <Option type="QString" name="line_style" value="dash"/>
            <Option type="QString" name="line_width" value="0.3"/>
            <Option type="QString" name="line_width_unit" value="MM"/>
            <Option type="QString" name="offset" value="0"/>
            <Option type="QString" name="offset_unit" value="MM"/>
          </Option>
        </layer>
      </symbol>
    </symbols>
  </renderer-v2>
  <!-- Visibilite par echelle : attributs de <qgis> (hasScaleBasedVisibilityFlag /
       minScale / maxScale)  seule forme lue par QGIS. L'ancien bloc
       <rendering><minScale>100000</minScale></rendering> etait ignore (couche
       visible a toutes les echelles). Seuil inchange : 1:100 000. -->
</qgis>
