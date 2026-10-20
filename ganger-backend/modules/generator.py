import os
import jinja2

class SwiftGenerator:
    def __init__(self, template_dir='config'):
        self.template_dir = template_dir
        if os.path.exists(template_dir):
            self.env = jinja2.Environment(loader=jinja2.FileSystemLoader(template_dir))
        else:
            self.env = None

    def generate_view(self, view_name="MainAppView", swiftui_body="", swift_logic=""):
        """
        Renders a complete Swift file combining SwiftUI layout structure and business logic.
        Uses Jinja2 template ('config/swift_view.j2') if available, or falls back to standard template string.
        """
        try:
            if self.env and os.path.exists(os.path.join(self.template_dir, 'swift_view.j2')):
                template = self.env.get_template('swift_view.j2')
                return template.render(
                    view_name=view_name,
                    swiftui_body=swiftui_body,
                    swift_logic=swift_logic
                )
        except Exception as e:
            print(f"[SwiftGenerator Warning] Jinja2 template error: {e}")

        # Fallback template if config/swift_view.j2 is missing
        clean_body = swiftui_body if swiftui_body else '        Text("Hello, Migrated World!")'
        clean_logic = swift_logic if swift_logic else '// No extra logic supplied'

        return f"""import SwiftUI

struct {view_name}: View {{
    var body: some View {{
{clean_body}
    }}
}}

// --- Translated Logic & Business Models ---
{clean_logic}

#Preview {{
    {view_name}()
}}
"""