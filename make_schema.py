from pathlib import Path
T='''<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="urn:cardinal:training:preflight" xmlns:t="urn:cardinal:training:preflight" elementFormDefault="qualified">
  <!-- Open, authored teaching schema. Not a governmental or vendor format. -->
  <xs:simpleType name="Id"><xs:restriction base="xs:string"><xs:pattern value="[A-Za-z0-9_\\-]{1,40}"/></xs:restriction></xs:simpleType>
  <xs:simpleType name="Kind"><xs:restriction base="xs:string"><xs:pattern value="[a-z][a-z0-9_\\-]{0,31}"/></xs:restriction></xs:simpleType>
  <xs:simpleType name="Kbk"><xs:restriction base="xs:string"><xs:pattern value="[0-9]{20}"/></xs:restriction></xs:simpleType>
  <xs:simpleType name="Code"><xs:restriction base="xs:string"><xs:pattern value="[0-9]{3}"/></xs:restriction></xs:simpleType>
  <xs:simpleType name="Kfo"><xs:restriction base="xs:string"><xs:pattern value="[A-Z]"/></xs:restriction></xs:simpleType>
  <xs:simpleType name="Amount"><xs:restriction base="xs:string"><xs:pattern value="[0-9]{1,12}(\\.[0-9]{1,2})?"/></xs:restriction></xs:simpleType>
  <xs:element name="Batch"><xs:complexType><xs:sequence><xs:element name="Row" minOccurs="1" maxOccurs="500"><xs:complexType><xs:sequence>
   <xs:element name="Kind" type="t:Kind"/><xs:element name="KBK" type="t:Kbk"/><xs:element name="KVR" type="t:Code"/><xs:element name="KFO" type="t:Kfo"/><xs:element name="KOSGU" type="t:Code"/><xs:element name="Amount" type="t:Amount"/>
  </xs:sequence><xs:attribute name="id" type="t:Id" use="required"/></xs:complexType></xs:element></xs:sequence>
  <xs:attribute name="version" type="xs:string" fixed="@VERSION@" use="required"/><xs:attribute name="total" type="t:Amount" use="required"/></xs:complexType>
  <xs:unique name="UniqueRow"><xs:selector xpath="t:Row"/><xs:field xpath="@id"/></xs:unique></xs:element>
</xs:schema>
'''
base=Path(__file__).parent
for v in ['1.0','1.1']:(base/f'cardinal-training-{v}.xsd').write_text(T.replace('@VERSION@',v))
