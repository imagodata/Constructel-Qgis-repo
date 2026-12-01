<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="0">
  <!--
    osiris_phases_in_progress.qml - Phases de chantier en cours OSIRIS
    Couche source: osiris.phases_in_progress

    Categorise par status_fr, sur les valeurs reellement importees (prod
    18/11/2026) : Autorisée, En exécution, et trois etapes d'instruction
    (Passage chez l'administrateur, Passage en CCC, Passage en sCCC),
    meme rendu orange mais un symbole par categorie (2, 4, 5).
    Retirees : « Vergund » (libelle NL, jamais dans status_fr), « En cours »
    et « Avis flash » (aucune occurrence). Toute autre valeur -> « Autre ».
  -->
  <renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="0" forceraster="0">
    <!-- Rendu du 01/12/2026 (maquette validee par Simon) : remplace la
         description du rendu donnee en tete de fichier. Palette OSIRIS
         distincte de celle du reseau operateur : rouge #d62839 = gel, turquoise
         #00897b = chantier, gris #8a8a8a = couches secondaires ; aucune
         hachure. Test : tests/unit/test_osiris_styles_lisibles.py. -->
    <!-- Seules les phases « En exécution » sont dessinees (pointille fin
         turquoise, sans fond) ; les autres statuts ne le sont pas. -->
    <rules key="{ph-root}">
      <rule key="{ph-execution}" filter="&quot;status_fr&quot; = 'En exécution'" label="En exécution" symbol="0" description="Phase en exécution : contour turquoise pointillé, sans fond"/>
    </rules>
    <symbols>
      <!-- 0 : en execution - sans fond, contour pointille 0,35 mm -->
      <symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="0,137,123,0"/>
            <Option type="QString" name="joinstyle" value="bevel"/>
            <Option type="QString" name="offset" value="0,0"/>
            <Option type="QString" name="outline_color" value="0,137,123,255"/>
            <Option type="QString" name="outline_style" value="dot"/>
            <Option type="QString" name="outline_width" value="0.35"/>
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
