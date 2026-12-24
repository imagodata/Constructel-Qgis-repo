<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering|Fields|Forms|LayerConfiguration" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="0" readOnly="1">
  <!-- Conflits avec les zones figées — rendu simple et formulaire de consultation (Simon, 04/12/2026). Données OSIRIS importées, non modifiables depuis ce formulaire. -->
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
    <field name="commune_officielle" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="file_reference" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="gel_debut" configurationFlags="NoFlag">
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
    <field name="gel_fin" configurationFlags="NoFlag">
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
    <field name="id_frozen_zone" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="intervention_id" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="municipality" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="osiris_worksite_id" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="overlap_days" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="pct_wyre_affecte" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="severite" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="surface_conflit_m2" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="wyre_debut" configurationFlags="NoFlag">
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
    <field name="wyre_fin" configurationFlags="NoFlag">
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
    <field name="wyre_statut" configurationFlags="NoFlag">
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
    <alias field="commune_officielle" index="-1" name="Commune" />
    <alias field="file_reference" index="-1" name="Référence du dossier" />
    <alias field="gel_debut" index="-1" name="Début du gel" />
    <alias field="gel_fin" index="-1" name="Fin du gel" />
    <alias field="id_frozen_zone" index="-1" name="Identifiant zone figée" />
    <alias field="intervention_id" index="-1" name="Intervention id" />
    <alias field="municipality" index="-1" name="Municipality" />
    <alias field="osiris_worksite_id" index="-1" name="Identifiant chantier OSIRIS" />
    <alias field="overlap_days" index="-1" name="Chevauchement (jours)" />
    <alias field="pct_wyre_affecte" index="-1" name="Part du chantier affectée (%)" />
    <alias field="severite" index="-1" name="Sévérité" />
    <alias field="surface_conflit_m2" index="-1" name="Surface en conflit (m²)" />
    <alias field="wyre_debut" index="-1" name="Début du chantier" />
    <alias field="wyre_fin" index="-1" name="Fin du chantier" />
    <alias field="wyre_statut" index="-1" name="Statut du chantier" />
  </aliases>
  <editable>
    <field name="commune_officielle" editable="0" />
    <field name="file_reference" editable="0" />
    <field name="gel_debut" editable="0" />
    <field name="gel_fin" editable="0" />
    <field name="id_frozen_zone" editable="0" />
    <field name="intervention_id" editable="0" />
    <field name="municipality" editable="0" />
    <field name="osiris_worksite_id" editable="0" />
    <field name="overlap_days" editable="0" />
    <field name="pct_wyre_affecte" editable="0" />
    <field name="severite" editable="0" />
    <field name="surface_conflit_m2" editable="0" />
    <field name="wyre_debut" editable="0" />
    <field name="wyre_fin" editable="0" />
    <field name="wyre_statut" editable="0" />
  </editable>
  <editform tolerant="1" />
  <editforminit />
  <featformsuppress>0</featformsuppress>
  <editorlayout>tablayout</editorlayout>
  <attributeEditorForm>
    <attributeEditorContainer name="Consultation OSIRIS" type="Tab" groupBox="0" columnCount="1" showLabel="1">
      <attributeEditorContainer name="Identification" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="file_reference" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="osiris_worksite_id" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="id_frozen_zone" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="severite" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="commune_officielle" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates du gel" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="gel_debut" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="gel_fin" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates du chantier" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="wyre_debut" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="wyre_fin" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="wyre_statut" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Impact" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="overlap_days" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="surface_conflit_m2" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="pct_wyre_affecte" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Données techniques" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="1">
        <attributeEditorField name="intervention_id" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="municipality" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
    </attributeEditorContainer>
  </attributeEditorForm>
  <previewExpression>"file_reference"</previewExpression>
</qgis>
