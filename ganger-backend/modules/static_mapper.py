# ganger-backend/modules/static_mapper.py
import json
import os
import re
import threading
import xml.etree.ElementTree as ET

from modules.swift_check import check_swift_syntax


def hex_to_swift_color(hex_str: str) -> str:
    """#RRGGBB / #AARRGGBB / #RGB -> Color(red:green:blue:) (no custom extension needed)."""
    h = hex_str.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    alpha = None
    if len(h) == 8:
        alpha, h = int(h[:2], 16) / 255, h[2:]
    if len(h) != 6:
        return ""
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    out = f"Color(red: {r:.3f}, green: {g:.3f}, blue: {b:.3f})"
    if alpha is not None and alpha < 0.999:
        out += f".opacity({alpha:.2f})"
    return out


def swift_escape(text: str) -> str:
    """Make arbitrary text safe inside a Swift "..." literal."""
    text = text.replace("\\n", "\n").replace("\\'", "'")
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "")


_tls = threading.local()


class StaticMapper:
    """
    UC-24: Generate SwiftUI Layout.
    Converts Android XML layout files into idiomatic SwiftUI View structs
    and builds a structured UI component tree for interactive iOS preview (UC-26).
    """

    ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
    APP_NS = "{http://schemas.android.com/apk/res-auto}"

    SF_SYMBOL_MAP = {
        "search": "magnifyingglass",
        "home": "house.fill",
        "user": "person.circle.fill",
        "profile": "person.crop.circle",
        "settings": "gearshape.fill",
        "add": "plus.circle.fill",
        "plus": "plus",
        "delete": "trash",
        "edit": "pencil",
        "camera": "camera.fill",
        "photo": "photo.fill",
        "image": "photo.on.rectangle",
        "share": "square.and.arrow.up",
        "send": "paperplane.fill",
        "mail": "envelope.fill",
        "email": "envelope.fill",
        "lock": "lock.fill",
        "heart": "heart.fill",
        "favorite": "star.fill",
        "star": "star.fill",
        "bell": "bell.fill",
        "notification": "bell.fill",
        "location": "mappin.and.ellipse",
        "map": "map.fill",
        "back": "chevron.left",
        "close": "xmark",
        "check": "checkmark.circle.fill",
        "menu": "line.3.horizontal",
    }

    def __init__(self, rules_path="config/rules.json"):
        self.rules = {}
        if rules_path and os.path.exists(rules_path):
            try:
                with open(rules_path, "r", encoding="utf-8") as f:
                    self.rules = json.load(f)
            except Exception:
                self.rules = {}

    def _attr(self, elem, name: str, default: str = "") -> str:
        val = elem.attrib.get(f"{self.ANDROID_NS}{name}")
        if val is not None:
            return val
        val = elem.attrib.get(f"{self.APP_NS}{name}")
        if val is not None:
            return val
        return elem.attrib.get(name, default)

    def _clean_text(self, raw_text: str, fallback: str = "") -> str:
        if not raw_text:
            return fallback
        text = raw_text.strip()
        if text.startswith("@string/"):
            key = text.split("/", 1)[1]
            strings = getattr(_tls, "resources", {}).get("strings", {})
            if key in strings:
                return swift_escape(strings[key])
            return swift_escape(key.replace("_", " ").strip().title())
        if text.startswith("@+id/") or text.startswith("@id/"):
            key = text.split("/", 1)[-1].replace("_", " ").strip()
            return swift_escape(key.title())
        return swift_escape(text)

    def _clean_id(self, raw_id: str, fallback: str) -> str:
        if not raw_id:
            return fallback
        ident = raw_id.split("/")[-1]
        parts = re.split(r"[^a-zA-Z0-9]+", ident)
        parts = [p for p in parts if p]
        if not parts:
            return fallback
        first = parts[0][0].lower() + parts[0][1:]
        camel = first + "".join(p[0].upper() + p[1:] for p in parts[1:])
        if camel[0].isdigit():
            camel = f"field{camel}"
        if camel in ("class", "default", "func", "var", "let", "in", "is", "as", "self", "switch", "case", "for", "if", "else", "return", "init", "import"):
            camel += "Field"
        return camel

    def _map_sf_symbol(self, drawable_ref: str) -> str:
        if not drawable_ref:
            return "photo.fill"
        lower = drawable_ref.lower()
        for keyword, symbol in self.SF_SYMBOL_MAP.items():
            if keyword in lower:
                return symbol
        return "app.fill"

    def _parse_dp(self, val: str):
        if not val:
            return None
        m = re.match(r"^(\d+(?:\.\d+)?)\s*(?:dp|dip|sp|px)$", val.strip().lower())
        if m:
            return int(float(m.group(1)))
        return None

    def _swift_color(self, raw_color: str) -> str:
        if not raw_color:
            return ""
        c = raw_color.strip().lower()
        if c.startswith("@color/"):
            colors = getattr(_tls, "resources", {}).get("colors", {})
            key = raw_color.strip().split("/", 1)[1]
            if key in colors:
                return hex_to_swift_color(colors[key])
        if c.startswith("#"):
            converted = hex_to_swift_color(c)
            if converted:
                return converted
        if "purple" in c or "primary" in c or "accent" in c:
            return "Color.purple"
        if "blue" in c:
            return "Color.blue"
        if "green" in c:
            return "Color.green"
        if "red" in c or "error" in c:
            return "Color.red"
        if "gray" in c or "grey" in c or "secondary" in c:
            return "Color.secondary"
        if "white" in c:
            return "Color.white"
        if "black" in c:
            return "Color.primary"
        return ""

    def _css_color(self, raw_color: str) -> str:
        if not raw_color:
            return ""
        c = raw_color.strip()
        if c.startswith("#"):
            hex_digits = c.lstrip("#")
            if len(hex_digits) == 8:
                return f"#{hex_digits[2:]}"
            if len(hex_digits) in (3, 6):
                return f"#{hex_digits}"
        lower = c.lower()
        if "purple" in lower or "primary" in lower:
            return "#7C3AED"
        if "blue" in lower:
            return "#2563EB"
        if "green" in lower:
            return "#10B981"
        if "red" in lower:
            return "#EF4444"
        if "gray" in lower or "grey" in lower:
            return "#737373"
        return ""

    def generate_swiftui_bundle(self, xml_content: str, view_name: str = "MigratedView", resources: dict = None) -> dict:
        """UC-24: XML -> SwiftUI, resolving @string/@color via `resources`, then syntax-checked."""
        _tls.resources = resources or {"strings": {}, "colors": {}}
        bundle = self._generate_swiftui_bundle(xml_content, view_name)
        check = check_swift_syntax(bundle["swift_code"])
        bundle["syntax_ok"] = False if "// XML Parse Error" in bundle["swift_code"] else check["ok"]
        if check["ok"] is False:
            bundle.setdefault("warnings", []).append("Generated SwiftUI has syntax issues: " + "; ".join(e["text"] for e in check["errors"][:3]))
        return bundle

    def _generate_swiftui_bundle(self, xml_content: str, view_name: str = "MigratedView") -> dict:
        """
        UC-24: Parses Android XML into SwiftUI View code + interactive UI tree metadata.
        """
        clean_view_name = re.sub(r"[^a-zA-Z0-9]", "", view_name or "MigratedView") or "MigratedView"
        if not clean_view_name[0].isalpha():
            clean_view_name = "View" + clean_view_name

        if not xml_content or not xml_content.strip():
            fallback_code = self._wrap_swiftui_struct(
                clean_view_name,
                ['Text("Empty Android XML Layout")', "    .foregroundColor(.secondary)"],
                [],
                has_navigation=True,
                has_scroll=False,
            )
            return {
                "view_name": clean_view_name,
                "swift_code": fallback_code,
                "ui_tree": {
                    "type": "VStack",
                    "children": [{"type": "Text", "text": "Empty Android XML Layout", "variant": "body"}],
                },
                "widget_count": 1,
                "warnings": ["Empty XML layout provided; generated placeholder SwiftUI view."],
            }

        warnings = []
        sanitized_xml = re.sub(r"<!--.*?-->", "", xml_content, flags=re.DOTALL).strip()

        try:
            root = ET.fromstring(sanitized_xml)
        except ET.ParseError as exc:
            err_code = (
                f"// XML Parse Error: {exc}\n"
                f"import SwiftUI\n\n"
                f"struct {clean_view_name}: View {{\n"
                f"    var body: some View {{\n"
                f'        Text("Unable to parse XML layout")\n'
                f"            .foregroundColor(.red)\n"
                f"    }}\n"
                f"}}\n"
            )
            return {
                "view_name": clean_view_name,
                "swift_code": err_code,
                "ui_tree": {
                    "type": "VStack",
                    "children": [{"type": "Text", "text": f"XML Parse Error: {exc}", "variant": "error"}],
                },
                "widget_count": 0,
                "warnings": [f"XML Parse Error: {exc}"],
            }

        # Unwrap Jetpack DataBinding <layout> wrapper if present
        root_tag = root.tag.split("}")[-1]
        if root_tag == "layout":
            warnings.append("DataBinding <layout> wrapper unwrapped to root SwiftUI container.")
            layout_children = [
                child
                for child in list(root)
                if child.tag.split("}")[-1] not in ("data", "variable", "import")
            ]
            if layout_children:
                root = layout_children[0]

        state_vars = []
        used_ids = set()
        widget_counter = {"count": 0}

        def unique_state_name(base: str) -> str:
            candidate = base
            idx = 2
            while candidate in used_ids:
                candidate = f"{base}{idx}"
                idx += 1
            used_ids.add(candidate)
            return candidate

        def convert_node(elem, depth: int = 2):
            raw_tag = elem.tag.split("}")[-1]
            if raw_tag in ("data", "variable", "import", "requestFocus"):
                return [], None

            tag = raw_tag.split(".")[-1]
            indent = "    " * depth
            raw_id = self._attr(elem, "id")
            text_val = self._clean_text(self._attr(elem, "text"))
            hint_val = self._clean_text(self._attr(elem, "hint"))
            orientation = self._attr(elem, "orientation", "vertical").lower()
            padding_dp = self._parse_dp(self._attr(elem, "padding"))
            text_size_sp = self._parse_dp(self._attr(elem, "textSize"))
            text_style = self._attr(elem, "textStyle").lower()
            text_color_raw = self._attr(elem, "textColor")
            bg_raw = self._attr(elem, "background")
            src_raw = self._attr(elem, "src") or self._attr(elem, "srcCompat")

            swift_text_color = self._swift_color(text_color_raw)
            swift_bg = self._swift_color(bg_raw)
            css_text_color = self._css_color(text_color_raw)
            css_bg = self._css_color(bg_raw)

            children = list(elem)

            # 1. Containers
            if tag in (
                "LinearLayout",
                "ConstraintLayout",
                "RelativeLayout",
                "FrameLayout",
                "CoordinatorLayout",
                "ScrollView",
                "NestedScrollView",
                "CardView",
                "MaterialCardView",
                "merge",
            ):
                is_horizontal = tag == "LinearLayout" and orientation == "horizontal"
                is_scroll = tag in ("ScrollView", "NestedScrollView")
                is_zstack = tag in ("FrameLayout", "CoordinatorLayout")
                is_card = tag in ("CardView", "MaterialCardView")

                container_name = (
                    "ScrollView"
                    if is_scroll
                    else ("ZStack" if is_zstack else ("HStack" if is_horizontal else "VStack"))
                )

                child_lines = []
                child_nodes = []
                for ch in children:
                    c_lines, c_node = convert_node(ch, depth + 1)
                    child_lines.extend(c_lines)
                    if c_node:
                        child_nodes.append(c_node)

                if not child_lines:
                    child_lines.append(f"{indent}    Spacer()")

                if is_scroll:
                    lines = [f"{indent}ScrollView {{", f"{indent}    VStack(alignment: .leading, spacing: 14) {{"]
                    lines.extend(f"    {l}" for l in child_lines)
                    lines.append(f"{indent}    }}")
                    lines.append(f"{indent}}}")
                elif is_zstack:
                    lines = [f"{indent}ZStack {{"]
                    lines.extend(child_lines)
                    lines.append(f"{indent}}}")
                elif is_horizontal:
                    lines = [f"{indent}HStack(spacing: 12) {{"]
                    lines.extend(child_lines)
                    lines.append(f"{indent}}}")
                else:
                    lines = [f"{indent}VStack(alignment: .leading, spacing: 14) {{"]
                    lines.extend(child_lines)
                    lines.append(f"{indent}}}")

                if is_card:
                    lines.append(f"{indent}.padding(14)")
                    lines.append(f"{indent}.background(Color(.secondarySystemBackground))")
                    lines.append(f"{indent}.cornerRadius(12)")
                else:
                    if padding_dp:
                        lines.append(f"{indent}.padding({min(padding_dp, 32)})")
                    if swift_bg:
                        lines.append(f"{indent}.background({swift_bg})")

                tree_node = {
                    "type": "HStack" if is_horizontal else ("Card" if is_card else "VStack"),
                    "id": self._clean_id(raw_id, tag.lower()),
                    "bgColor": css_bg,
                    "children": child_nodes,
                }
                return lines, tree_node

            # 2. Toolbar / AppBar
            if tag in ("Toolbar", "MaterialToolbar", "AppBarLayout"):
                widget_counter["count"] += 1
                title = self._clean_text(self._attr(elem, "title"), "Screen Title")
                lines = [
                    f'{indent}Text("{title}")',
                    f"{indent}    .font(.headline)",
                    f"{indent}    .frame(maxWidth: .infinity, alignment: .leading)",
                ]
                return lines, {"type": "Toolbar", "text": title}

            # 3. BottomNavigationView / TabLayout
            if tag in ("BottomNavigationView", "TabLayout"):
                widget_counter["count"] += 1
                lines = [
                    f"{indent}// Bottom TabView navigation container",
                    f"{indent}HStack {{",
                    f'{indent}    Label("Home", systemImage: "house.fill")',
                    f"{indent}    Spacer()",
                    f'{indent}    Label("Explore", systemImage: "magnifyingglass")',
                    f"{indent}    Spacer()",
                    f'{indent}    Label("Profile", systemImage: "person.fill")',
                    f"{indent}}}",
                    f"{indent}.padding(.vertical, 8)",
                ]
                return lines, {
                    "type": "TabBar",
                    "items": ["Home", "Explore", "Profile"],
                }

            # 4. TextView
            if tag in ("TextView", "MaterialTextView", "AppCompatTextView"):
                widget_counter["count"] += 1
                label = text_val or "Sample Text"
                is_heading = (text_size_sp is not None and text_size_sp >= 20) or "bold" in text_style
                lines = [f'{indent}Text("{label}")']
                if text_size_sp and text_size_sp >= 22:
                    lines.append(f"{indent}    .font(.title2.bold())")
                elif text_size_sp and text_size_sp >= 18:
                    lines.append(f"{indent}    .font(.headline)")
                elif "bold" in text_style:
                    lines.append(f"{indent}    .font(.subheadline.bold())")
                else:
                    lines.append(f"{indent}    .font(.body)")

                if swift_text_color:
                    lines.append(f"{indent}    .foregroundColor({swift_text_color})")

                return lines, {
                    "type": "Text",
                    "id": self._clean_id(raw_id, "text"),
                    "text": label,
                    "variant": "heading" if is_heading else "body",
                    "color": css_text_color,
                }

            # 5. EditText / TextInputEditText
            if tag in ("EditText", "TextInputEditText", "TextInputLayout", "AutoCompleteTextView"):
                # If TextInputLayout wraps a child EditText, extract child hint
                if tag == "TextInputLayout" and children:
                    for ch in children:
                        ch_hint = self._clean_text(self._attr(ch, "hint"))
                        if ch_hint:
                            hint_val = ch_hint
                        ch_id = self._attr(ch, "id")
                        if ch_id and not raw_id:
                            raw_id = ch_id

                widget_counter["count"] += 1
                placeholder = hint_val or text_val or "Enter text..."
                state_var = unique_state_name(self._clean_id(raw_id, "inputText"))
                is_password = "password" in self._attr(elem, "inputType").lower()
                state_vars.append(f'@State private var {state_var}: String = "{text_val}"')

                field_ctor = "SecureField" if is_password else "TextField"
                lines = [
                    f'{indent}{field_ctor}("{placeholder}", text: ${state_var})',
                    f"{indent}    .textFieldStyle(.roundedBorder)",
                ]
                input_type = self._attr(elem, "inputType").lower()
                if "emailaddress" in input_type:
                    lines += [f"{indent}    .keyboardType(.emailAddress)", f"{indent}    .textInputAutocapitalization(.never)", f"{indent}    .autocorrectionDisabled()"]
                elif "number" in input_type or "phone" in input_type:
                    lines.append(f"{indent}    .keyboardType({'.phonePad' if 'phone' in input_type else '.numberPad'})")
                return lines, {
                    "type": "TextField",
                    "id": state_var,
                    "placeholder": placeholder,
                    "value": text_val,
                    "secure": is_password,
                }

            # 6. Button / MaterialButton / ImageButton / FAB
            if tag in ("Button", "MaterialButton", "AppCompatButton", "ImageButton", "FloatingActionButton"):
                widget_counter["count"] += 1
                btn_label = text_val or ("Add Item" if tag == "FloatingActionButton" else "Continue")
                action_id = self._clean_id(raw_id, "primaryButton")
                lines = [
                    f"{indent}Button(action: {{",
                    f'{indent}    // TODO: Handle {action_id} tap',
                    f"{indent}}}) {{",
                    f'{indent}    Text("{btn_label}")',
                    f"{indent}        .fontWeight(.semibold)",
                    f"{indent}        .frame(maxWidth: .infinity)",
                    f"{indent}        .padding(.vertical, 12)",
                    f"{indent}}}",
                    f"{indent}.buttonStyle(.borderedProminent)",
                    f"{indent}.tint({swift_bg or 'Color.purple'})",
                ]
                return lines, {
                    "type": "Button",
                    "id": action_id,
                    "text": btn_label,
                    "bgColor": css_bg or "#7C3AED",
                }

            # 7. Switch / CheckBox / ToggleButton / RadioButton
            if tag in ("Switch", "SwitchCompat", "SwitchMaterial", "CheckBox", "ToggleButton", "RadioButton"):
                widget_counter["count"] += 1
                toggle_label = text_val or "Enable Option"
                checked_default = self._attr(elem, "checked", "false").lower() == "true"
                state_var = unique_state_name(self._clean_id(raw_id, "isEnabled"))
                state_vars.append(
                    f"@State private var {state_var}: Bool = {'true' if checked_default else 'false'}"
                )
                lines = [
                    f'{indent}Toggle("{toggle_label}", isOn: ${state_var})',
                    f"{indent}    .tint(.purple)",
                ]
                return lines, {
                    "type": "Toggle",
                    "id": state_var,
                    "text": toggle_label,
                    "checked": checked_default,
                }

            # 8. SeekBar / Slider
            if tag in ("SeekBar", "Slider"):
                widget_counter["count"] += 1
                state_var = unique_state_name(self._clean_id(raw_id, "sliderValue"))
                state_vars.append(f"@State private var {state_var}: Double = 0.5")
                lines = [
                    f"{indent}Slider(value: ${state_var}, in: 0...1)",
                    f"{indent}    .tint(.purple)",
                ]
                return lines, {
                    "type": "Slider",
                    "id": state_var,
                    "value": 0.5,
                }

            # 9. ProgressBar
            if tag in ("ProgressBar", "CircularProgressIndicator", "LinearProgressIndicator"):
                widget_counter["count"] += 1
                lines = [f"{indent}ProgressView()"]
                return lines, {"type": "ProgressView", "id": self._clean_id(raw_id, "loader")}

            # 10. ImageView
            if tag in ("ImageView", "ShapeableImageView", "CircleImageView"):
                widget_counter["count"] += 1
                symbol = self._map_sf_symbol(src_raw or raw_id)
                lines = [
                    f'{indent}Image(systemName: "{symbol}")',
                    f"{indent}    .resizable()",
                    f"{indent}    .scaledToFit()",
                    f"{indent}    .frame(width: 48, height: 48)",
                    f"{indent}    .foregroundColor(.purple)",
                ]
                return lines, {
                    "type": "Image",
                    "id": self._clean_id(raw_id, "icon"),
                    "symbol": symbol,
                    "label": self._clean_text(src_raw, "Image Asset"),
                }

            # 11. RecyclerView / ListView
            if tag in ("RecyclerView", "ListView", "GridView"):
                widget_counter["count"] += 1
                list_id = self._clean_id(raw_id, "items")
                lines = [
                    f"{indent}List(0..<3, id: \\.self) {{ index in",
                    f"{indent}    HStack {{",
                    f'{indent}        Image(systemName: "doc.text.fill")',
                    f"{indent}            .foregroundColor(.purple)",
                    f'{indent}        Text("{list_id.capitalize()} Row \\(index + 1)")',
                    f"{indent}    }}",
                    f"{indent}}}",
                    f"{indent}.listStyle(.plain)",
                ]
                return lines, {
                    "type": "List",
                    "id": list_id,
                    "items": [
                        f"{list_id.capitalize()} Item 1",
                        f"{list_id.capitalize()} Item 2",
                        f"{list_id.capitalize()} Item 3",
                    ],
                }

            # 12. Divider / Space / View
            if tag in ("View", "Space"):
                height_dp = self._parse_dp(self._attr(elem, "layout_height"))
                if height_dp and height_dp <= 2:
                    return [f"{indent}Divider()"], {"type": "Divider"}
                return [f"{indent}Spacer().frame(height: 12)"], None

            # Fallback for custom views
            widget_counter["count"] += 1
            swift_target = self.rules.get(tag, "VStack")
            lines = [f'{indent}// Mapped custom Android component <{tag}> -> {swift_target}', f'{indent}Text("{tag}")']
            return lines, {"type": "Text", "text": f"<{tag}> Component", "variant": "caption"}

        wrap_scroll = root_tag not in ("ScrollView", "NestedScrollView")
        root_depth = 3 + (1 if wrap_scroll else 0)   # NavigationStack(+1) [ScrollView(+1)] body
        body_lines, root_tree = convert_node(root, depth=root_depth)
        if not root_tree:
            root_tree = {"type": "VStack", "children": []}
        root_indent = len("    " * root_depth)
        root_has_padding = any(l.startswith(" " * root_indent + ".padding(") and not l.startswith(" " * (root_indent + 1)) for l in body_lines)
        if any(w in " ".join(body_lines) for w in ("BottomNavigationView", "TabView")):
            warnings.append("Bottom navigation tab items are placeholders; map them from your menu resource.")
        if root_tag == "ConstraintLayout" or "ConstraintLayout" in sanitized_xml:
            warnings.append("ConstraintLayout constraints are not translated; children are stacked vertically.")
        if re.search(r"RecyclerView|ListView|GridView", sanitized_xml):
            warnings.append("List rows are placeholders; convert the item layout/adapter and bind real data.")

        swift_code = self._wrap_swiftui_struct(
            clean_view_name,
            body_lines,
            state_vars,
            has_navigation=True,
            has_scroll=wrap_scroll,
            scroll_padding=not root_has_padding,
        )

        return {
            "view_name": clean_view_name,
            "swift_code": swift_code,
            "ui_tree": root_tree,
            "widget_count": widget_counter["count"],
            "warnings": warnings,
        }

    def _wrap_swiftui_struct(
        self,
        view_name: str,
        body_lines: list,
        state_vars: list,
        has_navigation: bool = True,
        has_scroll: bool = True,
        scroll_padding: bool = True,
    ) -> str:
        title = re.sub(r"([a-z])([A-Z])", r"\1 \2", re.sub(r"^(Activity|Fragment)|View$", "", view_name)).strip() or view_name
        lines = [
            f"// Generated by Ganger Android-to-iOS Migration System (UC-24)",
            f"import SwiftUI",
            f"",
            f"struct {view_name}: View {{",
        ]

        if state_vars:
            for sv in state_vars:
                lines.append(f"    {sv}")
            lines.append("")

        lines.append("    var body: some View {")
        if has_navigation:
            lines.append("        NavigationStack {")
        if has_scroll:
            lines.append("            ScrollView {")

        lines.extend(body_lines)

        if has_scroll:
            if scroll_padding:
                lines.append("                .padding(16)")
            lines.append("            }")
        if has_navigation:
            lines.append(f'            .navigationTitle("{title}")')
            lines.append("            .navigationBarTitleDisplayMode(.inline)")
            lines.append("        }")

        lines.append("    }")
        lines.append("}")
        lines.append("")
        lines.append("#Preview {")
        lines.append(f"    {view_name}()")
        lines.append("}")
        return "\n".join(lines)

    def map_ui(self, xml_content: str, view_name: str = "MigratedView") -> str:
        return self.generate_swiftui_bundle(xml_content, view_name=view_name)["swift_code"]