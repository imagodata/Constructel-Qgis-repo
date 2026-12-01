<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="0">
  <!--
    osiris_chantiers_autorises.qml - Style QGIS pour les chantiers autorises OSIRIS
    Couche source: osiris.v_chantiers_proches ou osiris.chantiers_autorises

    Categorise par procedure, sur les codes reellement importes d'OSIRIS
    (A, E, PCA, CA ; constat prod du 18/11/2026). Libelles : docs/integrations/OSIRIS_BRUSSELS.md §4.1-4.2.
    Les anciennes categories OSIRIS / OSIRIS_LIGHT / URGENCE etaient le
    vocabulaire des dossiers Farois (chantier.*), jamais present ici.
  -->
  <renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">
    <!-- Rendu du 01/12/2026 (maquette validee par Simon) : remplace la
         description du rendu donnee en tete de fichier. Palette OSIRIS
         distincte de celle du reseau operateur : rouge #d62839 = gel, turquoise
         #00897b = chantier, gris #8a8a8a = couches secondaires ; aucune
         hachure. Test : tests/unit/test_osiris_styles_lisibles.py. -->
    <!-- Couche secondaire : contour gris fin, sans fond. -->
    <symbols>
      <!-- 0 : contour gris 0,3 mm, sans fond -->
      <symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="138,138,138,0"/>
            <Option type="QString" name="joinstyle" value="bevel"/>
            <Option type="QString" name="offset" value="0,0"/>
            <Option type="QString" name="outline_color" value="138,138,138,255"/>
            <Option type="QString" name="outline_style" value="solid"/>
            <Option type="QString" name="outline_width" value="0.3"/>
            <Option type="QString" name="outline_width_unit" value="MM"/>
            <Option type="QString" name="style" value="no"/>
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
