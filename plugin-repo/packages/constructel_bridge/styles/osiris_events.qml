<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering|Fields|Forms|LayerConfiguration" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="0" readOnly="1">
  <!-- Événements OSIRIS — rendu simple et formulaire de consultation (Simon, 04/12/2026). Données OSIRIS importées, non modifiables depuis ce formulaire. -->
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
    <field name="description_evt" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="true" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="duration" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="end_date" configurationFlags="NoFlag">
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
    <field name="evt_status_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="evt_status_nl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="id_evt" configurationFlags="NoFlag">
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
    <field name="name_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="name_nl" configurationFlags="NoFlag">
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
    <field name="road_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="road_nl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="start_date" configurationFlags="NoFlag">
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
    <field name="surface" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="type_evt_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="type_evt_nl" configurationFlags="NoFlag">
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
    <alias field="creation_date" index="-1" name="Création dans OSIRIS" />
    <alias field="description_evt" index="-1" name="Description" />
    <alias field="duration" index="-1" name="Durée (jours)" />
    <alias field="end_date" index="-1" name="Fin" />
    <alias field="evt_status_fr" index="-1" name="Statut de l’événement" />
    <alias field="evt_status_nl" index="-1" name="Evt status nl" />
    <alias field="id_evt" index="-1" name="Identifiant événement" />
    <alias field="imp_fr" index="-1" name="Impétrant" />
    <alias field="imp_nl" index="-1" name="Imp nl" />
    <alias field="imported_at" index="-1" name="Dernier import dans Farois" />
    <alias field="name_fr" index="-1" name="Nom" />
    <alias field="name_nl" index="-1" name="Name nl" />
    <alias field="ogc_fid" index="-1" name="Identifiant technique" />
    <alias field="road_fr" index="-1" name="Voirie" />
    <alias field="road_nl" index="-1" name="Road nl" />
    <alias field="start_date" index="-1" name="Début" />
    <alias field="surface" index="-1" name="Surface (m²)" />
    <alias field="type_evt_fr" index="-1" name="Type d’événement" />
    <alias field="type_evt_nl" index="-1" name="Type evt nl" />
  </aliases>
  <editable>
    <field name="creation_date" editable="0" />
    <field name="description_evt" editable="0" />
    <field name="duration" editable="0" />
    <field name="end_date" editable="0" />
    <field name="evt_status_fr" editable="0" />
    <field name="evt_status_nl" editable="0" />
    <field name="id_evt" editable="0" />
    <field name="imp_fr" editable="0" />
    <field name="imp_nl" editable="0" />
    <field name="imported_at" editable="0" />
    <field name="name_fr" editable="0" />
    <field name="name_nl" editable="0" />
    <field name="ogc_fid" editable="0" />
    <field name="road_fr" editable="0" />
    <field name="road_nl" editable="0" />
    <field name="start_date" editable="0" />
    <field name="surface" editable="0" />
    <field name="type_evt_fr" editable="0" />
    <field name="type_evt_nl" editable="0" />
  </editable>
  <editform tolerant="1" />
  <editforminit />
  <featformsuppress>0</featformsuppress>
  <editorlayout>tablayout</editorlayout>
  <attributeEditorForm>
    <attributeEditorContainer name="Consultation OSIRIS" type="Tab" groupBox="0" columnCount="1" showLabel="1">
      <attributeEditorContainer name="Identification" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="id_evt" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="name_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imp_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="type_evt_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="evt_status_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="duration" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Détails" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="description_evt" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="road_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="surface" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Données techniques" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="1">
        <attributeEditorField name="creation_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="evt_status_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imp_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imported_at" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="name_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="ogc_fid" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="road_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="type_evt_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
    </attributeEditorContainer>
  </attributeEditorForm>
  <previewExpression>"name_fr"</previewExpression>
</qgis>
