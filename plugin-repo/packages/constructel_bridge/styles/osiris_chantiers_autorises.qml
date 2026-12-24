<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering|Fields|Forms|LayerConfiguration" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="0" readOnly="1">
  <!-- Chantiers autorisés OSIRIS — rendu simple et formulaire de consultation (Simon, 04/12/2026). Données OSIRIS importées, non modifiables depuis ce formulaire. -->
  <renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">
    <symbols>
      <symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="138,138,138,0" />
            <Option type="QString" name="joinstyle" value="bevel" />
            <Option type="QString" name="offset" value="0,0" />
            <Option type="QString" name="outline_color" value="138,138,138,255" />
            <Option type="QString" name="outline_style" value="solid" />
            <Option type="QString" name="outline_width" value="0.3" />
            <Option type="QString" name="outline_width_unit" value="MM" />
            <Option type="QString" name="style" value="no" />
          </Option>
        </layer>
      </symbol>
    </symbols>
  </renderer-v2>
  <fieldConfiguration>
    <field name="authorized_end_date" configurationFlags="NoFlag">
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
    <field name="authorized_start_date" configurationFlags="NoFlag">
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
    <field name="av" configurationFlags="NoFlag">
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
    <field name="gml_id" configurationFlags="NoFlag">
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
    <field name="impetrant" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="methode" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="nature" configurationFlags="NoFlag">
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
    <field name="pgm_end_date" configurationFlags="NoFlag">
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
    <field name="pgm_start_date" configurationFlags="NoFlag">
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
    <field name="procedure" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="road_clas" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="statut" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="surf" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="type_imp" configurationFlags="NoFlag">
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
  </fieldConfiguration>
  <aliases>
    <alias field="authorized_end_date" index="-1" name="Fin autorisée" />
    <alias field="authorized_start_date" index="-1" name="Début autorisé" />
    <alias field="av" index="-1" name="Avis" />
    <alias field="creation_date" index="-1" name="Création dans OSIRIS" />
    <alias field="gml_id" index="-1" name="Identifiant source" />
    <alias field="id_ws" index="-1" name="Identifiant chantier OSIRIS" />
    <alias field="impetrant" index="-1" name="Impétrant" />
    <alias field="methode" index="-1" name="Méthode" />
    <alias field="nature" index="-1" name="Nature des travaux" />
    <alias field="ogc_fid" index="-1" name="Identifiant technique" />
    <alias field="pgm_end_date" index="-1" name="Fin programmée" />
    <alias field="pgm_start_date" index="-1" name="Début programmé" />
    <alias field="procedure" index="-1" name="Procédure" />
    <alias field="road_clas" index="-1" name="Classe de voirie" />
    <alias field="statut" index="-1" name="Statut OSIRIS" />
    <alias field="surf" index="-1" name="Surface (m²)" />
    <alias field="type_imp" index="-1" name="Type d’impétrant" />
    <alias field="zone_mro_id" index="-1" name="Identifiant MRO" />
  </aliases>
  <editable>
    <field name="authorized_end_date" editable="0" />
    <field name="authorized_start_date" editable="0" />
    <field name="av" editable="0" />
    <field name="creation_date" editable="0" />
    <field name="gml_id" editable="0" />
    <field name="id_ws" editable="0" />
    <field name="impetrant" editable="0" />
    <field name="methode" editable="0" />
    <field name="nature" editable="0" />
    <field name="ogc_fid" editable="0" />
    <field name="pgm_end_date" editable="0" />
    <field name="pgm_start_date" editable="0" />
    <field name="procedure" editable="0" />
    <field name="road_clas" editable="0" />
    <field name="statut" editable="0" />
    <field name="surf" editable="0" />
    <field name="type_imp" editable="0" />
    <field name="zone_mro_id" editable="0" />
  </editable>
  <editform tolerant="1" />
  <editforminit />
  <featformsuppress>0</featformsuppress>
  <editorlayout>tablayout</editorlayout>
  <attributeEditorForm>
    <attributeEditorContainer name="Consultation OSIRIS" type="Tab" groupBox="0" columnCount="1" showLabel="1">
      <attributeEditorContainer name="Identification" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="id_ws" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="impetrant" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="procedure" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="statut" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates autorisées" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="authorized_start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="authorized_end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates programmées" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="pgm_start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="pgm_end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Détails" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="nature" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="methode" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="road_clas" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="surf" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="av" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="type_imp" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Données techniques" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="1">
        <attributeEditorField name="creation_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="gml_id" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="ogc_fid" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="zone_mro_id" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
    </attributeEditorContainer>
  </attributeEditorForm>
  <previewExpression>"id_ws"</previewExpression>
</qgis>
