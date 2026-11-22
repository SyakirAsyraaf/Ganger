import json
import re
import xml.etree.ElementTree as ET
from html import unescape
from pathlib import Path


class StaticMapper:
    """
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
            return ""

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
