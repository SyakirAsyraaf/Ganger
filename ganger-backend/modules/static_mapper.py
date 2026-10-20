# modules/static_mapper.py
import json
import re
import xml.etree.ElementTree as ET

class StaticMapper:
    """
    Converts Android XML layouts to SwiftUI view structures.
    Handles DataBinding tags, package name stripping, and resource string formatting.
    """
    def __init__(self, rules_path='config/rules.json'):
        with open(rules_path, 'r') as f:
            self.rules = json.load(f)

    def map_ui(self, xml_string):
        if not xml_string or not xml_string.strip():
            return ""

        # Remove XML comments
        clean_xml = re.sub(r'<!--.*?-->', '', xml_string, flags=re.DOTALL).strip()
        
        try:
            root = ET.fromstring(clean_xml)
        except Exception as e:
            return f"// XML Parse Error: {e}"

        # 🛠️ DataBinding Handler: If root is <layout>, jump to actual UI root layout inside
        root_tag = root.tag.split('}')[-1]
        if root_tag == 'layout':
            real_root = None
            for child in root:
                child_tag = child.tag.split('}')[-1]
                if child_tag not in ['data', 'import', 'variable']:
                    real_root = child
                    break
            if real_root is not None:
                root = real_root

        return self._parse_node(root)

    def _parse_node(self, node):
        raw_tag = node.tag.split('}')[-1]
        
        # Skip DataBinding metadata tags
        if raw_tag in ['data', 'import', 'variable']:
            return ""

        # Extract base class name (e.g. com.google.android.material.textfield.TextInputLayout -> TextInputLayout)
        clean_tag = raw_tag.split('.')[-1]
        swiftui_tag = self.rules.get(clean_tag, self.rules.get(raw_tag, "VStack"))

        # Extract attributes
        clean_attribs = {k.split('}')[-1]: v for k, v in node.attrib.items()}
        
        # Clean text & string resources (@string/login -> "Login")
        text_val = clean_attribs.get('text', '')
        if text_val:
            text_val = re.sub(r'^@string/', '', text_val).replace('_', ' ').title()
            text_val = f'"{text_val}"'

        children_code = ""
        for child in node:
            child_res = self._parse_node(child)
            if child_res.strip():
                children_code += child_res + "\n"

        if children_code.strip():
            if text_val:
                return f"{swiftui_tag}({text_val}) {{\n    {children_code.strip()}\n}}"
            return f"{swiftui_tag} {{\n    {children_code.strip()}\n}}"
        else:
            return f"{swiftui_tag}({text_val})" if text_val else f"{swiftui_tag}()"