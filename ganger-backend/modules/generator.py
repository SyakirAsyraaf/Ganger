
import re
from pathlib import Path

import jinja2


class SwiftGenerator:
    """
    Generates SwiftUI source files from a UI body and translated logic.

    The generated source should be validated with the Swift compiler.
    """

    def __init__(self, template_dir="config"):
        # Resolve the template path relative to this Python file's project
        # root, rather than relying only on the current working directory.
        project_root = Path(__file__).resolve().parent.parent
        supplied_path = Path(template_dir)

        if supplied_path.is_absolute():
            self.template_dir = supplied_path
        else:
            self.template_dir = project_root / supplied_path

        self.env = None

        if self.template_dir.is_dir():
            self.env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(str(self.template_dir)),
                autoescape=False,
                undefined=jinja2.StrictUndefined,
                keep_trailing_newline=True,
            )

    @staticmethod
    def _validate_view_name(view_name):
        """Ensure the view name is a valid simple Swift type identifier."""
        if not isinstance(view_name, str):
            raise ValueError("view_name must be a string.")

        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", view_name):
            raise ValueError(
                f"Invalid Swift view name: {view_name!r}"
            )

        # Swift keywords may need escaping and are best avoided here.
        swift_keywords = {
            "class", "struct", "enum", "protocol", "extension",
            "func", "var", "let", "if", "else", "switch",
            "case", "return", "import", "self", "Self",
        }

        if view_name in swift_keywords:
            raise ValueError(
                f"'{view_name}' is a Swift keyword; choose another name."
            )

        return view_name

    def generate_view(
        self,
        view_name="MainAppView",
        swiftui_body="",
        swift_logic="",
    ):
        """Render a complete Swift source file."""

        view_name = self._validate_view_name(view_name)

        if not isinstance(swiftui_body, str):
            raise TypeError("swiftui_body must be a string.")

        if not isinstance(swift_logic, str):
            raise TypeError("swift_logic must be a string.")

        clean_body = swiftui_body.strip() or 'Text("Hello, Migrated World!")'
        clean_logic = swift_logic.strip() or "// No extra logic supplied"

        # Prefer the configured Jinja2 template.
        if self.env is not None:
            try:
                template = self.env.get_template("swift_view.j2")

                return template.render(
                    view_name=view_name,
                    swiftui_body=clean_body,
                    swift_logic=clean_logic,
                )

            except jinja2.TemplateError as exc:
                # Make the failure visible, then use the fallback.
                print(
                    f"[SwiftGenerator Warning] "
                    f"Template rendering failed: {exc}"
                )

        # Predictable fallback when the template is missing or invalid.
        indented_body = "\n".join(
            "        " + line if line.strip() else ""
            for line in clean_body.splitlines()
        )

        return f"""import SwiftUI

struct {view_name}: View {{
    var body: some View {{
{indented_body}
    }}
}}

// MARK: - Translated Logic and Business Models
{clean_logic}

#Preview {{
    {view_name}()
}}
"""
