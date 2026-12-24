<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Labeling|Rendering|Fields|Forms|LayerConfiguration" hasScaleBasedVisibilityFlag="1" minScale="200000" maxScale="1" labelsEnabled="1" readOnly="1">
  <!-- Zones figées OSIRIS — rendu simple et formulaire de consultation (Simon, 04/12/2026), rendu révisé le 08/12/2026 (décision 4) : gel en cours en contour rouge plein et fond à 15 %, gel à venir en contour rouge tireté sans fond, gel expiré non dessiné. Données OSIRIS importées, non modifiables depuis ce formulaire. -->
  <renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="0" forceraster="0">
    <rules key="{fz-root}">
      <rule key="{fz-en-cours}" filter="coalesce(&quot;start_date&quot; &lt;= now(), true) AND coalesce(&quot;end_date&quot; &gt;= now(), true)" label="Zones figées en cours" symbol="0" />
      <rule key="{fz-a-venir}" filter="coalesce(&quot;start_date&quot; &gt; now(), false)" label="Zones figées à venir" symbol="1" />
    </rules>
    <symbols>
      <symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="214,40,57,38" />
            <Option type="QString" name="joinstyle" value="bevel" />
            <Option type="QString" name="offset" value="0,0" />
            <Option type="QString" name="outline_color" value="214,40,57,255" />
            <Option type="QString" name="outline_style" value="solid" />
            <Option type="QString" name="outline_width" value="0.5" />
            <Option type="QString" name="outline_width_unit" value="MM" />
            <Option type="QString" name="style" value="solid" />
          </Option>
        </layer>
      </symbol>
      <symbol type="fill" name="1" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleFill" enabled="1" locked="0" pass="0">
          <Option type="Map">
            <Option type="QString" name="color" value="214,40,57,0" />
            <Option type="QString" name="joinstyle" value="bevel" />
            <Option type="QString" name="offset" value="0,0" />
            <Option type="QString" name="outline_color" value="214,40,57,255" />
            <Option type="QString" name="outline_style" value="dash" />
            <Option type="QString" name="outline_width" value="0.5" />
            <Option type="QString" name="outline_width_unit" value="MM" />
            <Option type="QString" name="style" value="no" />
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
      <rule key="{fz-lbl-a-venir}" description="Gel à venir : date de début" filter="coalesce(&quot;start_date&quot; &gt; now(), false)" scalemindenom="1" scalemaxdenom="5000">
        <settings calloutType="simple">
          <text-style fieldName="'gel à venir · ' || format_date(&quot;start_date&quot;, 'MM/yyyy')" isExpression="1" fontFamily="Arial" namedStyle="" fontSize="8" fontSizeUnit="Point" fontWeight="50" fontItalic="0" fontUnderline="0" fontStrikeout="0" fontLetterSpacing="0" fontWordSpacing="0" fontKerning="1" capitalization="0" textColor="214,40,57,255" textOpacity="1" blendMode="0" multilineHeight="1" useSubstitutions="0" allowHtml="0" textOrientation="horizontal" previewBkgrdColor="255,255,255,255">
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
    <field name="id_frozen_zone" configurationFlags="NoFlag">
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
    <field name="ogc_fid" configurationFlags="NoFlag">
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
  </fieldConfiguration>
  <aliases>
    <alias field="end_date" index="-1" name="Fin" />
    <alias field="id_frozen_zone" index="-1" name="Identifiant zone figée" />
    <alias field="id_ph" index="-1" name="Identifiant phase OSIRIS" />
    <alias field="id_ws" index="-1" name="Identifiant chantier OSIRIS" />
    <alias field="ogc_fid" index="-1" name="Identifiant technique" />
    <alias field="start_date" index="-1" name="Début" />
  </aliases>
  <editable>
    <field name="end_date" editable="0" />
    <field name="id_frozen_zone" editable="0" />
    <field name="id_ph" editable="0" />
    <field name="id_ws" editable="0" />
    <field name="ogc_fid" editable="0" />
    <field name="start_date" editable="0" />
  </editable>
  <editform tolerant="1" />
  <editforminit />
  <featformsuppress>0</featformsuppress>
  <editorlayout>tablayout</editorlayout>
  <attributeEditorForm>
    <attributeEditorContainer name="Consultation OSIRIS" type="Tab" groupBox="0" columnCount="1" showLabel="1">
      <attributeEditorContainer name="Identification" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="id_frozen_zone" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="id_ws" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="id_ph" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Période de gel" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="0">
        <attributeEditorField name="start_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
        <attributeEditorField name="end_date" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
      <attributeEditorContainer name="Données techniques" type="GroupBox" groupBox="1" columnCount="2" showLabel="1" collapsed="1">
        <attributeEditorField name="ogc_fid" showLabel="1" horizontalStretch="1" verticalStretch="0" />
      </attributeEditorContainer>
    </attributeEditorContainer>
  </attributeEditorForm>
  <previewExpression>"id_frozen_zone"</previewExpression>
</qgis>
