<<<<<<< HEAD
=======
# ganger-backend/modules/static_mapper.py
>>>>>>> main
import json
import os
import re
import xml.etree.ElementTree as ET
from html import unescape
from pathlib import Path



class StaticMapper:
    """
<<<<<<< HEAD
    Converts Android XML layouts into SwiftUI view snippets.

    Supports:
    - Nested translation rules (target, strategy, fallback)
    - Legacy string-based rules
    - DataBinding layout wrappers
    - Android namespace and package-qualified tags
    - Basic layout, text, visibility, and dimension modifiers
    - Migration warnings for unsupported or ambiguous features

    Note:
    Generated output is a SwiftUI view snippet, not a complete
    SwiftUI application. State, resources, and event handlers may
    require additional processing.
    """

    ANDROID_URI = "http://schemas.android.com/apk/res/android"
    NAMESPACES = {
        "android": "http://schemas.android.com/apk/res/android",
        "app": "http://schemas.android.com/apk/res-auto",
        "tools": "http://schemas.android.com/tools",
    }
    CONTAINERS = {
        "VStack",
        "HStack",
        "ZStack",
        "LazyVStack",
        "LazyHStack",
        "LazyVGrid",
        "List",
        "ScrollView",
    }
    TEXT_VIEWS = {"TextView", "Text"}
    INPUT_VIEWS = {
        "EditText",
        "TextInputEditText",
        "OutlinedTextField",
        "BasicTextField",
    }

    def __init__(self, rules_path="config/rules.json"):
        path = Path(rules_path)
        with path.open("r", encoding="utf-8") as file:
            self.rules = json.load(file)
        self.warnings = []
        self._state_count = 0

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------
    def map_ui(self, xml_string):
        """Convert XML into a SwiftUI view snippet."""
        self.warnings = []
        self._state_count = 0

        if not xml_string or not xml_string.strip():
=======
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
            key = text.replace("@string/", "").replace("_", " ").strip()
            return key.title()
        if text.startswith("@+id/") or text.startswith("@id/"):
            key = text.split("/", 1)[-1].replace("_", " ").strip()
            return key.title()
        return text

    def _clean_id(self, raw_id: str, fallback: str) -> str:
        if not raw_id:
            return fallback
        ident = raw_id.split("/")[-1]
        parts = re.split(r"[^a-zA-Z0-9]+", ident)
        parts = [p for p in parts if p]
        if not parts:
            return fallback
        camel = parts[0].lower() + "".join(p.capitalize() for p in parts[1:])
        if camel[0].isdigit():
            camel = f"field_{camel}"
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
>>>>>>> main
            return ""
        c = raw_color.strip().lower()
        if c.startswith("#"):
            hex_digits = c.lstrip("#")
            if len(hex_digits) == 8:
                hex_digits = hex_digits[2:]
            if len(hex_digits) == 6:
                return f'Color(hex: "#{hex_digits.upper()}")'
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

    def generate_swiftui_bundle(self, xml_content: str, view_name: str = "MigratedView") -> dict:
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

<<<<<<< HEAD
        # XML comments may contain arbitrary text.
        clean_xml = re.sub(r"<!--.*?-->", "", xml_string, flags=re.DOTALL).strip()
        clean_xml = self._ensure_namespaces(clean_xml)

        try:
            root = ET.fromstring(clean_xml)
        except ET.ParseError as exc:
            return f"// XML Parse Error: {exc}"

        # Android DataBinding wraps the actual layout in <layout>.
        if self._local_name(root.tag) == "layout":
            real_root = next(
                (
                    child
                    for child in root
                    if self._local_name(child.tag) not in {"data", "import", "variable"}
                ),
                None,
            )
            if real_root is None:
                return "// No UI layout found inside DataBinding wrapper."
            root = real_root

        code = self._parse_node(root)
        if not code:
            code = "EmptyView()"

        if self.warnings:
            warning_comments = "\n".join(
                f"// TODO: {warning}" for warning in dict.fromkeys(self.warnings)
            )
            return f"{warning_comments}\n{code}"

        return code

    # ------------------------------------------------------------------
    # XML helpers
    # ------------------------------------------------------------------
    @classmethod
    def _ensure_namespaces(cls, xml):
        """
        Layout snippets often use android:/app:/tools: prefixes without
        declaring them, which makes the XML parser fail. Declare any
        missing prefixes on the first element.
        """
        declarations = []
        for prefix, uri in cls.NAMESPACES.items():
            used = re.search(rf"\b{prefix}:[A-Za-z_]", xml)
            declared = f"xmlns:{prefix}=" in xml
            if used and not declared:
                declarations.append(f'xmlns:{prefix}="{uri}"')

        if not declarations:
            return xml

        # First real start tag (skips <?xml ... ?> and <!DOCTYPE>).
        return re.sub(
            r"<([A-Za-z_][\w.\-:]*)",
            lambda m: f"<{m.group(1)} {' '.join(declarations)}",
            xml,
            count=1,
        )

    @staticmethod
    def _local_name(name):
        """Remove XML namespace and package qualification."""
        return name.split("}")[-1].split(".")[-1]

    def _get_attributes(self, node):
        """
        Provide local-name attribute lookups.

        Example:
        {android-uri}layout_width -> layout_width
        """
        attrs = {}
        for key, value in node.attrib.items():
            local = key.split("}")[-1]
            attrs[local] = value
        return attrs

    def _get_rule(self, tag):
        """Look up XML rules in the new or legacy configuration."""
        xml_rules = self.rules.get("xml_views_to_swiftui", {})
        rule = xml_rules.get(tag)

        if rule is None:
            # Backward compatibility with a flat mapping.
            rule = self.rules.get(tag)

        if rule is None:
            return None

        # New rules use {"target": ..., "strategy": ...}.
        if isinstance(rule, dict):
            return rule

        # Legacy rules use {"Button": "Button"}.
        if isinstance(rule, str):
            return {"target": rule, "strategy": "legacy_mapping"}

        return None

    # ------------------------------------------------------------------
    # Target resolution
    # ------------------------------------------------------------------
    def _resolve_target(self, tag, attrs, rule):
        """Resolve context-dependent targets."""
        target = rule.get("target", "UnknownView")

        # --- Decisions based on the Android tag -----------------------
        if tag == "LinearLayout":
            return "HStack" if attrs.get("orientation") == "horizontal" else "VStack"

        if tag == "RelativeLayout":
            self.warnings.append(
                "RelativeLayout positioning may require manual layout analysis."
            )
            return "ZStack"

        if tag == "ConstraintLayout":
            self.warnings.append(
                "ConstraintLayout constraints are not fully translated."
            )
            return "ZStack"

        if tag == "RecyclerView":
            layout_manager = (
                attrs.get("layoutManager", "") + " " + attrs.get("spanCount", "")
            ).lower()
            if "grid" in layout_manager:
                self.warnings.append("RecyclerView grid columns need verification.")
                return "LazyVGrid"
            self.warnings.append(
                "RecyclerView item layout and scrolling need verification."
            )
            return "LazyVStack"

        if tag in {"EditText", "TextInputEditText"}:
            return self._input_target(attrs)

        if tag == "ImageButton":
            return "Button"

        if tag in {"RadioButton", "RadioGroup", "Spinner"}:
            self.warnings.append(f"{tag} requires selection-state and option mapping.")
            return "Picker"

        if tag == "RatingBar":
            self.warnings.append("RatingBar needs a custom rating control and state.")
            return "HStack"

        if tag == "WebView":
            self.warnings.append(
                "WebView requires a WKWebView UIViewRepresentable wrapper."
            )
            return "WebViewPlaceholder"

        if tag == "TabLayout":
            self.warnings.append(
                "TabLayout selection and pager synchronization need review."
            )
            return "Picker"

        if tag in {"ViewPager", "ViewPager2"}:
            self.warnings.append(f"{tag} paging behavior needs verification.")
            return "TabView"

        # --- Decisions based on the rule's target ---------------------
        if target == "VStack_or_HStack":
            return "HStack" if attrs.get("orientation") == "horizontal" else "VStack"

        if target == "layout_container":
            return "ZStack"

        if target == "container":
            return "VStack"

        if target == "screen_structure":
            self.warnings.append(
                "Scaffold requires separate navigation and screen-structure mapping."
            )
            return "VStack"

        if target == "toolbar":
            self.warnings.append(
                "Toolbar must be generated in a NavigationStack context."
            )
            return "VStack"

        if target == "toolbar_or_container":
            self.warnings.append("AppBarLayout may require custom scrolling behavior.")
            return "VStack"

        if target == "selection_control":
            return "Picker"

        if target == "TextField_or_SecureField":
            return self._input_target(attrs)

        # Targets that require special SwiftUI generation.
        if target == "ScrollView(.horizontal)":
            return "HorizontalScrollView"

        if target == "WKWebView":
            self.warnings.append("Generate a WKWebView UIViewRepresentable wrapper.")
            return "WebViewPlaceholder"

        if target == "List_or_LazyVStack_or_LazyVGrid":
            return "LazyVStack"

        return target

    @staticmethod
    def _input_target(attrs):
        input_type = attrs.get("inputType", "").lower()
        return "SecureField" if "password" in input_type else "TextField"

    # ------------------------------------------------------------------
    # Node parsing
    # ------------------------------------------------------------------
    def _parse_node(self, node):
        raw_tag = self._local_name(node.tag)

        if raw_tag in {"data", "import", "variable"}:
            return ""

        attrs = self._get_attributes(node)

        # Skip hidden views entirely (including their children).
        visibility = attrs.get("visibility", "visible")
        if visibility == "gone":
            return ""

        rule = self._get_rule(raw_tag)

        if rule is None:
            self.warnings.append(
                f"Unknown component '{raw_tag}'; generated a fallback container."
            )
            target = "VStack"
        else:
            target = self._resolve_target(raw_tag, attrs, rule)

        child_codes = []
        for child in node:
            child_code = self._parse_node(child)
            if child_code.strip():
                child_codes.append(child_code)

        # Text can appear as an Android attribute.
        text_value = attrs.get("text") or attrs.get("hint") or ""

        if text_value.startswith("@string/"):
            resource_name = text_value[len("@string/") :]
            text_value = resource_name.replace("_", " ").title()
            self.warnings.append(
                f"String resource '@string/{resource_name}' was approximated; "
                "resolve it from Android resources for exact text."
            )

        text_value = unescape(text_value)

        if visibility == "invisible":
            self.warnings.append(
                f"{raw_tag} uses invisible visibility; layout-space behavior "
                "needs verification."
            )

        code = self._build_view(raw_tag, target, attrs, text_value, child_codes)
        code = self._apply_modifiers(code, raw_tag, attrs)

        if visibility == "invisible":
            code = self._chain(code, ".opacity(0)")

        return code

    # ------------------------------------------------------------------
    # View generation
    # ------------------------------------------------------------------
    @staticmethod
    def _indent(children, spaces=4):
        pad = " " * spaces
        return "\n".join(
            f"{pad}{line}" for child in children for line in child.splitlines()
        )

    def _build_view(self, tag, target, attrs, text_value, children):
        """Generate a base SwiftUI expression."""
        content = self._indent(children, 4)

        # Horizontal scrolling is a special container target.
        if target == "HorizontalScrollView":
            return f"ScrollView(.horizontal) {{\n{content or '    EmptyView()'}\n}}"

        # Container views.
        if target == "ScrollView":
            orientation = attrs.get("orientation", "vertical")
            axis = ".horizontal" if orientation == "horizontal" else ".vertical"
            return f"ScrollView({axis}) {{\n{content or '    EmptyView()'}\n}}"

        if target == "List":
            return f"List {{\n{content or '    EmptyView()'}\n}}"

        if target in {"VStack", "HStack"}:
            return (
                f"{target}(alignment: .center) {{\n"
                f"{content or '    EmptyView()'}\n"
                "}"
            )

        if target == "ZStack":
            return f"ZStack {{\n{content or '    EmptyView()'}\n}}"

        if target in {"LazyVStack", "LazyHStack"}:
            # Lazy stacks do not scroll by themselves, so wrap them.
            axis = ".horizontal" if target == "LazyHStack" else ".vertical"
            inner = self._indent(children, 8)
            return (
                f"ScrollView({axis}) {{\n"
                f"    {target} {{\n"
                f"{inner or '        EmptyView()'}\n"
                "    }\n"
                "}"
            )

        if target == "LazyVGrid":
            self.warnings.append(
                "LazyVGrid needs an appropriate GridItem column definition."
            )
            inner = self._indent(children, 8)
            return (
                "ScrollView {\n"
                "    LazyVGrid(columns: [GridItem(.flexible())]) {\n"
                f"{inner or '        EmptyView()'}\n"
                "    }\n"
                "}"
            )

        # Text views.
        if target == "Text":
            return f"Text({self._swift_string(text_value)})"

        # Buttons.
        if target == "Button":
            label = text_value or tag
            self.warnings.append(
                f"{tag} click behavior requires an action-handler mapping."
            )
            return (
                f"Button({self._swift_string(label)}) {{\n"
                "    // TODO: Connect Android click handler\n"
                "}"
            )

        # Text inputs.
        if target in {"TextField", "SecureField"}:
            placeholder = text_value or attrs.get("hint", "")
            self.warnings.append(
                f"{tag} needs a real @State or model binding; "
                "the generated constant binding is only a placeholder."
            )
            return f'{target}({self._swift_string(placeholder)}, text: .constant(""))'

        # Images.
        if target == "Image":
            src = attrs.get("src", "")
            resource = ""

            if src.startswith("@drawable/") or src.startswith("@mipmap/"):
                resource = src.split("/", 1)[1]
            elif src:
                resource = src.split("/")[-1]

            if resource:
                self.warnings.append(
                    f"Image resource '{resource}' must exist in the iOS asset catalog."
                )
                return f"Image({self._swift_string(resource)})"

            self.warnings.append("Image source is missing or unresolved.")
            return 'Image(systemName: "photo")'

        if target == "AsyncImage":
            self.warnings.append("AsyncImage needs a resolved remote URL.")
            return (
                "AsyncImage(url: nil) { image in\n"
                "    image.resizable()\n"
                "} placeholder: {\n"
                "    ProgressView()\n"
                "}"
            )

        if target == "Toggle":
            self.warnings.append(f"{tag} needs a Boolean state binding.")
            return (
                f"Toggle({self._swift_string(text_value or tag)}, "
                "isOn: .constant(false))"
            )

        if target == "Slider":
            self.warnings.append("Slider needs a numeric state binding and range.")
            return "Slider(value: .constant(0.0), in: 0...100)"

        if target == "ProgressView":
            return "ProgressView()"

        if target == "TabView":
            self.warnings.append(
                "TabView selection and tab-item configuration need mapping."
            )
            return f"TabView {{\n{content or '    EmptyView()'}\n}}"

        if target == "Picker":
            self.warnings.append(f"{tag} needs selection state and mapped options.")
            return (
                'Picker("Select an option", selection: .constant(0)) {\n'
                '    Text("Option 1").tag(0)\n'
                "}"
            )

        if target == "WebViewPlaceholder":
            return 'Text("WebView requires a WKWebView wrapper")'

        if target == "EmptyView":
            return "EmptyView()"

        # Fallback for custom or not-yet-supported target types.
        if children:
            return f"VStack {{\n{content}\n}}"

        self.warnings.append(
            f"Target '{target}' has no dedicated generator; emitted EmptyView."
        )
        return "EmptyView()"

    @staticmethod
    def _swift_string(value):
        """Escape a Python string for a Swift string literal."""
        escaped = (
            str(value)
            .replace("\\", "\\\\")  # must run first
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\r", "\\r")
            .replace("\t", "\\t")
        )
        return f'"{escaped}"'

    # ------------------------------------------------------------------
    # Modifiers
    # ------------------------------------------------------------------
    @staticmethod
    def _chain(code, modifier):
        """
        Append a SwiftUI modifier on its own line. Leading-dot chaining
        on a new line is valid Swift, and it keeps multi-line blocks
        (VStack { ... }) readable.
        """
        return f"{code}\n    {modifier}"

    def _apply_modifiers(self, code, tag, attrs):
        """
        Translate basic Android XML attributes to SwiftUI modifiers.

        Order matters in SwiftUI: padding -> text styling -> frame ->
        background -> opacity/accessibility -> margin (outer padding).
        """
        # Padding (inside the background).
        padding = attrs.get("padding")
        if padding:
            value = self._dimension(padding)
            if value is not None:
                code = self._chain(code, f".padding({value})")
            else:
                self.warnings.append(
                    f"Padding value '{padding}' needs resource resolution."
                )

        # Text size.
        text_size = attrs.get("textSize")
        if text_size:
            value = self._dimension(text_size)
            if value is not None:
                code = self._chain(code, f".font(.system(size: {value}))")
            else:
                self.warnings.append(
                    f"Text size '{text_size}' needs dimension resolution."
                )

        # Text color.
        text_color = attrs.get("textColor")
        if text_color:
            color = self._swift_color(text_color)
            if color:
                code = self._chain(code, f".foregroundStyle({color})")
            else:
                self.warnings.append(
                    f"Text color '{text_color}' needs resource resolution."
                )

        # Text alignment.
        text_alignment = attrs.get("textAlignment", "").lower()
        alignment_map = {
            "center": ".center",
            "textstart": ".leading",
            "textend": ".trailing",
            "viewstart": ".leading",
            "viewend": ".trailing",
        }
        if text_alignment in alignment_map and tag in self.TEXT_VIEWS:
            code = self._chain(
                code, f".multilineTextAlignment({alignment_map[text_alignment]})"
            )

        # Width and height, merged into a single .frame(...) call.
        width = attrs.get("layout_width")
        height = attrs.get("layout_height")
        frame_args = []

        if width == "match_parent":
            frame_args.append("maxWidth: .infinity")
        elif width and width not in {"wrap_content", "0dp"}:
            value = self._dimension(width)
            if value is not None:
                frame_args.append(f"width: {value}")

        if height == "match_parent":
            frame_args.append("maxHeight: .infinity")
        elif height and height not in {"wrap_content", "0dp"}:
            value = self._dimension(height)
            if value is not None:
                frame_args.append(f"height: {value}")

        if frame_args:
            code = self._chain(code, f".frame({', '.join(frame_args)})")

        if width == "0dp" or height == "0dp":
            self.warnings.append(
                "0dp often represents constraint-driven sizing; "
                "verify the generated frame."
            )

        # Background (after padding and frame so it covers them).
        background = attrs.get("background")
        if background and background.startswith("#"):
            color = self._swift_color(background)
            if color:
                code = self._chain(code, f".background({color})")
        elif background and background.startswith("@color/"):
            color_name = background.split("/", 1)[1]
            code = self._chain(
                code, f".background(Color({self._swift_string(color_name)}))"
            )
            self.warnings.append(
                f"Verify that color resource '{color_name}' exists in iOS assets."
            )

        # Alpha.
        alpha = attrs.get("alpha")
        if alpha:
            try:
                opacity = max(0.0, min(1.0, float(alpha)))
                code = self._chain(code, f".opacity({self._num(opacity)})")
            except ValueError:
                self.warnings.append(f"Alpha value '{alpha}' is not numeric.")

        # Content description.
        description = attrs.get("contentDescription")
        if description and not description.startswith("@string/"):
            code = self._chain(
                code, f".accessibilityLabel({self._swift_string(description)})"
            )

        # Margin: outside the background, so it is applied last as an
        # outer padding. It is still only an approximation of Android
        # margins, which depend on the parent layout.
        margin = attrs.get("layout_margin")
        if margin:
            value = self._dimension(margin)
            if value is not None:
                code = self._chain(code, f".padding({value}) // approximates margin")
                self.warnings.append(
                    "layout_margin was approximated with outer padding; "
                    "consider stack spacing instead."
                )
            else:
                self.warnings.append("Margin needs parent-aware spacing conversion.")

        return code

    # ------------------------------------------------------------------
    # Value helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _num(value):
        """Format 8.0 as 8 and keep real decimals."""
        value = float(value)
        return str(int(value)) if value.is_integer() else str(round(value, 3))

    @classmethod
    def _dimension(cls, value):
        """
        Parse a numeric Android dimension.

        dp, sp, px and pt values are used as approximate SwiftUI points.
        Resource references and percentages require additional resolution.
        """
        if not value:
            return None

        match = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*(dp|dip|sp|px|pt)?\s*", value)
        if not match:
            return None

        return cls._num(match.group(1))

    @staticmethod
    def _swift_color(value):
        """Translate common Android hex colors into SwiftUI Color."""
        value = value.strip()
        if not value.startswith("#"):
            return None

        hex_value = value[1:]

        try:
            if len(hex_value) == 3:
                red, green, blue = (int(char * 2, 16) for char in hex_value)
                alpha = 255
            elif len(hex_value) == 4:
                # Android #ARGB
                alpha, red, green, blue = (int(char * 2, 16) for char in hex_value)
            elif len(hex_value) == 6:
                red = int(hex_value[0:2], 16)
                green = int(hex_value[2:4], 16)
                blue = int(hex_value[4:6], 16)
                alpha = 255
            elif len(hex_value) == 8:
                # Android #AARRGGBB
                alpha = int(hex_value[0:2], 16)
                red = int(hex_value[2:4], 16)
                green = int(hex_value[4:6], 16)
                blue = int(hex_value[6:8], 16)
            else:
                return None

            return (
                "Color(.sRGB, "
                f"red: {red / 255:.4f}, "
                f"green: {green / 255:.4f}, "
                f"blue: {blue / 255:.4f}, "
                f"opacity: {alpha / 255:.4f})"
            )
        except ValueError:
            return None
=======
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

        body_lines, root_tree = convert_node(root, depth=3)
        if not root_tree:
            root_tree = {"type": "VStack", "children": []}

        swift_code = self._wrap_swiftui_struct(
            clean_view_name,
            body_lines,
            state_vars,
            has_navigation=True,
            has_scroll=root_tag not in ("ScrollView", "NestedScrollView"),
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
    ) -> str:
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
            lines.append("                .padding(16)")
            lines.append("            }")
        if has_navigation:
            lines.append(f'            .navigationTitle("{view_name}")')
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
>>>>>>> main
