<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering|Fields|Forms|LayerConfiguration" hasScaleBasedVisibilityFlag="1" minScale="100000" maxScale="1" labelsEnabled="0" readOnly="1">
  <!-- Phases OSIRIS — rendu simple et formulaire de consultation (Simon, 04/12/2026). Données OSIRIS importées, non modifiables depuis ce formulaire. -->
  <renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="0" forceraster="0">
    <rules key="{ph-root}">
      <rule key="{ph-execution}" filter="&quot;status_fr&quot; = 'En exécution'" label="En exécution" symbol="0" description="Phase en exécution : contour turquoise pointillé, sans fond" />
    </rules>
    <symbols>
      <symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="0,137,123,0" />
            <Option type="QString" name="joinstyle" value="bevel" />
            <Option type="QString" name="offset" value="0,0" />
            <Option type="QString" name="outline_color" value="0,137,123,255" />
            <Option type="QString" name="outline_style" value="dot" />
            <Option type="QString" name="outline_width" value="0.35" />
            <Option type="QString" name="outline_width_unit" value="MM" />
            <Option type="QString" name="style" value="no" />
          </Option>
        </layer>
      </symbol>
    </symbols>
  </renderer-v2>
  <fieldConfiguration>
    <field name="auto_duration" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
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
    <field name="av_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="av_nl" configurationFlags="NoFlag">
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
    <field name="impetrant_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="impetrant_nl" configurationFlags="NoFlag">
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
    <field name="last_duration" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="last_end_date" configurationFlags="NoFlag">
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
    <field name="last_start_date" configurationFlags="NoFlag">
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
    <field name="methode_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="methode_nl" configurationFlags="NoFlag">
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
    <field name="ph_label_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="true" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="ph_label_nl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="phase_nr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="real_duration" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="real_end_date" configurationFlags="NoFlag">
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
    <field name="real_start_date" configurationFlags="NoFlag">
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
    <field name="type" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="type_impetrant_fr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_bus" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_cent_divi" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_cycl" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_heavy_vehicle" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_metro" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_park" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_pmr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_publ_tran_infr" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_side_walk" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_train" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_tram" configurationFlags="NoFlag">
      <editWidget type="TextEdit">
        <config>
          <Option type="Map">
            <Option name="IsMultiline" type="bool" value="false" />
          </Option>
        </config>
      </editWidget>
    </field>
    <field name="yn_voir_pert" configurationFlags="NoFlag">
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
    <alias field="auto_duration" index="-1" name="Durée autorisée (jours)" />
    <alias field="auto_end_date" index="-1" name="Fin autorisée" />
    <alias field="auto_start_date" index="-1" name="Début autorisé" />
    <alias field="av_fr" index="-1" name="Avis" />
    <alias field="av_nl" index="-1" name="Av nl" />
    <alias field="id_ph" index="-1" name="Identifiant phase OSIRIS" />
    <alias field="id_ws" index="-1" name="Identifiant chantier OSIRIS" />
    <alias field="impetrant_fr" index="-1" name="Impétrant" />
    <alias field="impetrant_nl" index="-1" name="Impetrant nl" />
    <alias field="imported_at" index="-1" name="Dernier import dans Farois" />
    <alias field="last_duration" index="-1" name="Durée programmée (jours)" />
    <alias field="last_end_date" index="-1" name="Fin programmée" />
    <alias field="last_start_date" index="-1" name="Début programmé" />
    <alias field="methode_fr" index="-1" name="Méthode" />
    <alias field="methode_nl" index="-1" name="Methode nl" />
    <alias field="nature_fr" index="-1" name="Nature des travaux" />
    <alias field="nature_nl" index="-1" name="Nature nl" />
    <alias field="ogc_fid" index="-1" name="Identifiant technique" />
    <alias field="ph_label_fr" index="-1" name="Objet de la phase" />
    <alias field="ph_label_nl" index="-1" name="Ph label nl" />
    <alias field="phase_nr" index="-1" name="Numéro de phase" />
    <alias field="real_duration" index="-1" name="Durée réalisée (jours)" />
    <alias field="real_end_date" index="-1" name="Fin réalisée" />
    <alias field="real_start_date" index="-1" name="Début réalisé" />
    <alias field="status_fr" index="-1" name="Statut OSIRIS" />
    <alias field="status_nl" index="-1" name="Status nl" />
    <alias field="type" index="-1" name="Type" />
    <alias field="type_impetrant_fr" index="-1" name="Type d’impétrant" />
    <alias field="yn_bus" index="-1" name="Yn bus" />
    <alias field="yn_cent_divi" index="-1" name="Yn cent divi" />
    <alias field="yn_cycl" index="-1" name="Yn cycl" />
    <alias field="yn_heavy_vehicle" index="-1" name="Yn heavy vehicle" />
    <alias field="yn_metro" index="-1" name="Yn metro" />
    <alias field="yn_park" index="-1" name="Yn park" />
    <alias field="yn_pmr" index="-1" name="Yn pmr" />
    <alias field="yn_publ_tran_infr" index="-1" name="Yn publ tran infr" />
    <alias field="yn_side_walk" index="-1" name="Yn side walk" />
    <alias field="yn_train" index="-1" name="Yn train" />
    <alias field="yn_tram" index="-1" name="Yn tram" />
    <alias field="yn_voir_pert" index="-1" name="Yn voir pert" />
    <alias field="zone_mro_id" index="-1" name="Identifiant MRO" />
  </aliases>
  <editable>
    <field name="auto_duration" editable="0" />
    <field name="auto_end_date" editable="0" />
    <field name="auto_start_date" editable="0" />
    <field name="av_fr" editable="0" />
    <field name="av_nl" editable="0" />
    <field name="id_ph" editable="0" />
    <field name="id_ws" editable="0" />
    <field name="impetrant_fr" editable="0" />
    <field name="impetrant_nl" editable="0" />
    <field name="imported_at" editable="0" />
    <field name="last_duration" editable="0" />
    <field name="last_end_date" editable="0" />
    <field name="last_start_date" editable="0" />
    <field name="methode_fr" editable="0" />
    <field name="methode_nl" editable="0" />
    <field name="nature_fr" editable="0" />
    <field name="nature_nl" editable="0" />
    <field name="ogc_fid" editable="0" />
    <field name="ph_label_fr" editable="0" />
    <field name="ph_label_nl" editable="0" />
    <field name="phase_nr" editable="0" />
    <field name="real_duration" editable="0" />
    <field name="real_end_date" editable="0" />
    <field name="real_start_date" editable="0" />
    <field name="status_fr" editable="0" />
    <field name="status_nl" editable="0" />
    <field name="type" editable="0" />
    <field name="type_impetrant_fr" editable="0" />
    <field name="yn_bus" editable="0" />
    <field name="yn_cent_divi" editable="0" />
    <field name="yn_cycl" editable="0" />
    <field name="yn_heavy_vehicle" editable="0" />
    <field name="yn_metro" editable="0" />
    <field name="yn_park" editable="0" />
    <field name="yn_pmr" editable="0" />
    <field name="yn_publ_tran_infr" editable="0" />
    <field name="yn_side_walk" editable="0" />
    <field name="yn_train" editable="0" />
    <field name="yn_tram" editable="0" />
    <field name="yn_voir_pert" editable="0" />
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
        <attributeEditorField name="id_ph" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="phase_nr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="ph_label_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="impetrant_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="status_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates autorisées" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="auto_start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="auto_end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="auto_duration" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Dates programmées" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="last_start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="last_end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="last_duration" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Réalisation" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="real_start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="real_end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="real_duration" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Détails" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="nature_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="methode_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="av_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="type_impetrant_fr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Données techniques" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="1">
        <attributeEditorField name="av_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="impetrant_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="imported_at" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="methode_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="nature_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="ogc_fid" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="ph_label_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="status_nl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="type" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_bus" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_cent_divi" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_cycl" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_heavy_vehicle" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_metro" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_park" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_pmr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_publ_tran_infr" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_side_walk" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_train" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_tram" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="yn_voir_pert" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="zone_mro_id" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
    </attributeEditorContainer>
  </attributeEditorForm>
  <previewExpression>"id_ph"</previewExpression>
</qgis>
