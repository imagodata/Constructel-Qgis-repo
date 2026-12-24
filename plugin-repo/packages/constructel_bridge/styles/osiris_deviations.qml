<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering|Fields|Forms|LayerConfiguration" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="0" readOnly="1">
  <!-- Déviations OSIRIS — rendu simple et formulaire de consultation (Simon, 04/12/2026). Données OSIRIS importées, non modifiables depuis ce formulaire. -->
  <renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">
    <symbols>
      <symbol type="line" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleLine" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="capstyle" value="flat" />
            <Option type="QString" name="joinstyle" value="round" />
            <Option type="QString" name="line_color" value="138,138,138,255" />
            <Option type="QString" name="line_style" value="dash" />
            <Option type="QString" name="line_width" value="0.3" />
            <Option type="QString" name="line_width_unit" value="MM" />
            <Option type="QString" name="offset" value="0" />
            <Option type="QString" name="offset_unit" value="MM" />
          </Option>
        </layer>
      </symbol>
    </symbols>
  </renderer-v2>
  <fieldConfiguration>
    <field name="cmnt_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="true" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="cmnt_nl" configurationFlags="NoFlag">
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
    <field name="horaire_lov" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="id_deviation_line" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="id_deviation_plan" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="id_ph" configurationFlags="NoFlag">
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
    <field name="lab_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="lab_nl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="line_type_lov" configurationFlags="NoFlag">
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
    <field name="type_user_lov" configurationFlags="NoFlag">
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
    <alias field="cmnt_fr" index="-1" name="Commentaire" />
    <alias field="cmnt_nl" index="-1" name="Cmnt nl" />
    <alias field="creation_date" index="-1" name="Création dans OSIRIS" />
    <alias field="horaire_lov" index="-1" name="Horaire" />
    <alias field="id_deviation_line" index="-1" name="Identifiant de la déviation" />
    <alias field="id_deviation_plan" index="-1" name="Identifiant du plan de déviation" />
    <alias field="id_ph" index="-1" name="Identifiant phase OSIRIS" />
    <alias field="id_ws" index="-1" name="Identifiant chantier OSIRIS" />
    <alias field="imported_at" index="-1" name="Dernier import dans Farois" />
    <alias field="lab_fr" index="-1" name="Libellé" />
    <alias field="lab_nl" index="-1" name="Lab nl" />
    <alias field="line_type_lov" index="-1" name="Type de déviation" />
    <alias field="ogc_fid" index="-1" name="Identifiant technique" />
    <alias field="type_user_lov" index="-1" name="Usagers concernés" />
  </aliases>
  <editable>
    <field name="cmnt_fr" editable="0" />
    <field name="cmnt_nl" editable="0" />
    <field name="creation_date" editable="0" />
    <field name="horaire_lov" editable="0" />
    <field name="id_deviation_line" editable="0" />
    <field name="id_deviation_plan" editable="0" />
    <field name="id_ph" editable="0" />
    <field name="id_ws" editable="0" />
    <field name="imported_at" editable="0" />
    <field name="lab_fr" editable="0" />
    <field name="lab_nl" editable="0" />
    <field name="line_type_lov" editable="0" />
    <field name="ogc_fid" editable="0" />
    <field name="type_user_lov" editable="0" />
  </editable>
  <editform tolerant="1" />
  <editforminit />
  <featformsuppress>0</featformsuppress>
  <editorlayout>tablayout</editorlayout>
  <attributeEditorForm>
    <attributeEditorContainer name="Consultation OSIRIS" type="Tab" groupBox="0" columnCount="1" showLabel="1">
      <attributeEditorContainer name="Identification" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="id_ws" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="id_ph" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="lab_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="id_deviation_plan" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="id_deviation_line" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Détails" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="cmnt_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="horaire_lov" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="line_type_lov" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="type_user_lov" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Données techniques" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="1">
        <attributeEditorField name="cmnt_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="creation_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imported_at" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="lab_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="ogc_fid" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
    </attributeEditorContainer>
  </attributeEditorForm>
  <previewExpression>"lab_fr"</previewExpression>
</qgis>
