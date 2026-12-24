<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering|Fields|Forms|LayerConfiguration" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="1" readOnly="1">
  <!-- Chantiers OSIRIS — rendu simple et formulaire de consultation (Simon, 04/12/2026). Données OSIRIS importées, non modifiables depuis ce formulaire. -->
  <renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="0" forceraster="0">
    <rules key="{ws-root}">
      <rule key="{osiris_worksites-visible}" filter="coalesce(coalesce(&quot;auto_end_date&quot;, &quot;pgm_end_date&quot;) &gt;= to_date(now()), true)" label="Chantiers en cours ou à venir" symbol="0" />
    </rules>
    <symbols>
      <symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="0,137,123,26" />
            <Option type="QString" name="joinstyle" value="bevel" />
            <Option type="QString" name="offset" value="0,0" />
            <Option type="QString" name="outline_color" value="0,137,123,255" />
            <Option type="QString" name="outline_style" value="solid" />
            <Option type="QString" name="outline_width" value="0.5" />
            <Option type="QString" name="outline_width_unit" value="MM" />
            <Option type="QString" name="style" value="solid" />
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
            <text-buffer bufferDraw="1" bufferSize="1" bufferSizeUnits="MM" bufferColor="255,255,255,255" bufferOpacity="0.85" bufferNoFill="0" bufferJoinStyle="128" bufferBlendMode="0" />
            <text-mask maskEnabled="0" />
            <background shapeDraw="0" />
            <shadow shadowDraw="0" />
            <dd_properties>
              <Option type="Map">
                <Option type="QString" name="name" value="" />
                <Option name="properties" />
                <Option type="QString" name="type" value="collection" />
              </Option>
            </dd_properties>
            <substitutions />
          </text-style>
          <text-format wrapChar="" autoWrapLength="0" multilineAlign="1" formatNumbers="0" decimals="0" plussign="0" addDirectionSymbol="0" />
          <placement placement="1" centroidInside="1" centroidWhole="0" quadOffset="4" fitInPolygonOnly="0" dist="0" distUnits="MM" xOffset="0" yOffset="0" offsetUnits="MM" rotationAngle="0" priority="5" overlapHandling="PreventOverlap" allowDegraded="0" />
          <rendering drawLabels="1" scaleVisibility="0" obstacle="0" obstacleFactor="1" obstacleType="1" labelPerPart="0" mergeLines="0" minFeatureSize="0" limitNumLabels="0" maxNumLabels="2000" fontLimitPixelSize="0" upsidedownLabels="0" displayAll="0" zIndex="0" unplacedVisibility="0" />
          <dd_properties>
            <Option type="Map">
              <Option type="QString" name="name" value="" />
              <Option name="properties" />
              <Option type="QString" name="type" value="collection" />
            </Option>
          </dd_properties>
        </settings>
      </rule>
    </rules>
  </labeling>
  <fieldConfiguration>
    <field name="auto_end_date" configurationFlags="NoFlag">
      <editWidget type="DateTime">
        <config>
          <Option type="Map">
            <Option name="display_format" type="QString" value="dd/MM/yyyy" />
            <Option name="field_iso_format" type="bool" value="true" />
            <Option name="calendar_popup" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="auto_start_date" configurationFlags="NoFlag">
      <editWidget type="DateTime">
        <config>
          <Option type="Map">
            <Option name="display_format" type="QString" value="dd/MM/yyyy" />
            <Option name="field_iso_format" type="bool" value="true" />
            <Option name="calendar_popup" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="classe_voirie" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="coor_nbr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="creation_date" configurationFlags="NoFlag">
      <editWidget type="DateTime">
        <config>
          <Option type="Map">
            <Option name="display_format" type="QString" value="dd/MM/yyyy HH:mm" />
            <Option name="field_iso_format" type="bool" value="true" />
            <Option name="calendar_popup" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="dura_open" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="gv_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="gv_type" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="id_ws" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="imp_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="imp_nl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="imp_type" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="imp_type_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="imported_at" configurationFlags="NoFlag">
      <editWidget type="DateTime">
        <config>
          <Option type="Map">
            <Option name="display_format" type="QString" value="dd/MM/yyyy HH:mm" />
            <Option name="field_iso_format" type="bool" value="true" />
            <Option name="calendar_popup" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="inte_refe" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="label_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="true" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="label_nl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="mro_code" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="nature_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="nature_nl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="ogc_fid" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="parent_id_ws" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="pgm_end_date" configurationFlags="NoFlag">
      <editWidget type="DateTime">
        <config>
          <Option type="Map">
            <Option name="display_format" type="QString" value="dd/MM/yyyy" />
            <Option name="field_iso_format" type="bool" value="true" />
            <Option name="calendar_popup" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="pgm_start_date" configurationFlags="NoFlag">
      <editWidget type="DateTime">
        <config>
          <Option type="Map">
            <Option name="display_format" type="QString" value="dd/MM/yyyy" />
            <Option name="field_iso_format" type="bool" value="true" />
            <Option name="calendar_popup" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="procedure" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="status_date" configurationFlags="NoFlag">
      <editWidget type="DateTime">
        <config>
          <Option type="Map">
            <Option name="display_format" type="QString" value="dd/MM/yyyy HH:mm" />
            <Option name="field_iso_format" type="bool" value="true" />
            <Option name="calendar_popup" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="status_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="status_nl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="surface" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="urgence" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_avis_ccc" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="zone_mro_id" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="zp_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
  </fieldConfiguration>
  <aliases>
    <alias field="auto_end_date" index="-1" name="Fin autorisée" />
    <alias field="auto_start_date" index="-1" name="Début autorisé" />
    <alias field="classe_voirie" index="-1" name="Classe de voirie" />
    <alias field="coor_nbr" index="-1" name="Numéro de coordination" />
    <alias field="creation_date" index="-1" name="Création dans OSIRIS" />
    <alias field="dura_open" index="-1" name="Durée d’ouverture (jours)" />
    <alias field="gv_fr" index="-1" name="Gestionnaire de voirie" />
    <alias field="gv_type" index="-1" name="Type de gestionnaire" />
    <alias field="id_ws" index="-1" name="Identifiant chantier OSIRIS" />
    <alias field="imp_fr" index="-1" name="Impétrant" />
    <alias field="imp_nl" index="-1" name="Imp nl" />
    <alias field="imp_type" index="-1" name="Imp type" />
    <alias field="imp_type_fr" index="-1" name="Imp type fr" />
    <alias field="imported_at" index="-1" name="Dernier import dans Farois" />
    <alias field="inte_refe" index="-1" name="Référence interne" />
    <alias field="label_fr" index="-1" name="Objet du chantier" />
    <alias field="label_nl" index="-1" name="Label nl" />
    <alias field="mro_code" index="-1" name="Mro code" />
    <alias field="nature_fr" index="-1" name="Nature des travaux" />
    <alias field="nature_nl" index="-1" name="Nature nl" />
    <alias field="ogc_fid" index="-1" name="Identifiant technique" />
    <alias field="parent_id_ws" index="-1" name="Chantier parent" />
    <alias field="pgm_end_date" index="-1" name="Fin programmée" />
    <alias field="pgm_start_date" index="-1" name="Début programmé" />
    <alias field="procedure" index="-1" name="Procédure" />
    <alias field="status_date" index="-1" name="Date du statut" />
    <alias field="status_fr" index="-1" name="Statut OSIRIS" />
    <alias field="status_nl" index="-1" name="Status nl" />
    <alias field="surface" index="-1" name="Surface (m²)" />
    <alias field="urgence" index="-1" name="Urgence" />
    <alias field="yn_avis_ccc" index="-1" name="Yn avis ccc" />
    <alias field="zone_mro_id" index="-1" name="Identifiant MRO" />
    <alias field="zp_fr" index="-1" name="Zone de police" />
  </aliases>
  <editable>
    <field name="auto_end_date" editable="0" />
    <field name="auto_start_date" editable="0" />
    <field name="classe_voirie" editable="0" />
    <field name="coor_nbr" editable="0" />
    <field name="creation_date" editable="0" />
    <field name="dura_open" editable="0" />
    <field name="gv_fr" editable="0" />
    <field name="gv_type" editable="0" />
    <field name="id_ws" editable="0" />
    <field name="imp_fr" editable="0" />
    <field name="imp_nl" editable="0" />
    <field name="imp_type" editable="0" />
    <field name="imp_type_fr" editable="0" />
    <field name="imported_at" editable="0" />
    <field name="inte_refe" editable="0" />
    <field name="label_fr" editable="0" />
    <field name="label_nl" editable="0" />
    <field name="mro_code" editable="0" />
    <field name="nature_fr" editable="0" />
    <field name="nature_nl" editable="0" />
    <field name="ogc_fid" editable="0" />
    <field name="parent_id_ws" editable="0" />
    <field name="pgm_end_date" editable="0" />
    <field name="pgm_start_date" editable="0" />
    <field name="procedure" editable="0" />
    <field name="status_date" editable="0" />
    <field name="status_fr" editable="0" />
    <field name="status_nl" editable="0" />
    <field name="surface" editable="0" />
    <field name="urgence" editable="0" />
    <field name="yn_avis_ccc" editable="0" />
    <field name="zone_mro_id" editable="0" />
    <field name="zp_fr" editable="0" />
  </editable>
  <editform tolerant="1" />
  <editforminit />
  <featformsuppress>0</featformsuppress>
  <editorlayout>tablayout</editorlayout>
  <attributeEditorForm>
    <attributeEditorContainer name="Consultation OSIRIS" type="Tab" groupBox="0" columnCount="1" showLabel="1">
      <attributeEditorContainer name="Identification" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="id_ws" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imp_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="label_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="procedure" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="urgence" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="status_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates autorisées" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="auto_start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="auto_end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates programmées" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="pgm_start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="pgm_end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Détails" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="nature_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="gv_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="gv_type" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="classe_voirie" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="zp_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="inte_refe" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="coor_nbr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Données techniques" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="1">
        <attributeEditorField name="creation_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="dura_open" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imp_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imp_type" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imp_type_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imported_at" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="label_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="mro_code" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="nature_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="ogc_fid" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="parent_id_ws" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="status_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="status_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="surface" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_avis_ccc" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="zone_mro_id" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
    </attributeEditorContainer>
  </attributeEditorForm>
  <previewExpression>"id_ws"</previewExpression>
</qgis>
