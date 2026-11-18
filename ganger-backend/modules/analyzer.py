# ganger-backend/modules/analyzer.py
import os
import re


class Analyzer:
    """
    UC-13: Analyze Android Project Structure.
    Classifies UI layouts, XML resources, Kotlin/Java logic, and Gradle build files,
    and detects Android package metadata and architectural patterns.
    """

    LAYOUT_TAGS = (
        "<layout",
        "<LinearLayout",
        "<RelativeLayout",
        "<ConstraintLayout",
        "<ScrollView",
        "<FrameLayout",
        "<CoordinatorLayout",
        "<androidx.",
        "<android.widget.",
    )

    def classify_file(self, filepath: str, content: str = "") -> str:
        _, ext = os.path.splitext(filepath.lower())
        norm_path = filepath.replace("\\", "/").lower()

        if ext == ".xml":
            is_layout = "/layout" in norm_path or any(tag in (content or "") for tag in self.LAYOUT_TAGS)
            return "UI" if is_layout else "RESOURCE"
        if ext in (".kt", ".java"):
            return "LOGIC"
        if ext in (".gradle", ".kts", ".properties") or os.path.basename(norm_path) == "androidmanifest.xml":
            return "CONFIG"
        return "UNKNOWN"

    def analyze_structure(self, files: list) -> dict:
        ui_layouts = []
        xml_resources = []
        logic_files = []
        build_files = []
        directories = set()

        package_name = "com.example.androidapp"
        build_system = "Gradle (Groovy)"
        has_compose = False
        has_databinding = False
        has_viewmodel = False
        has_repository = False
        has_presenter = False
        activities = []
        fragments = []

        for f in files or []:
            path = (f.get("path") or f.get("filename") or "").replace("\\", "/")
            content = f.get("content") or ""
            fname = os.path.basename(path)
            ext = os.path.splitext(fname.lower())[1]

            parent_dir = os.path.dirname(path)
            if parent_dir:
                directories.add(parent_dir)

            if fname.endswith(".gradle.kts"):
                build_system = "Gradle (Kotlin DSL)"

            # Extract package name from AndroidManifest.xml or build.gradle
            if fname.lower() == "androidmanifest.xml":
                m = re.search(r'package\s*=\s*["\']([^"\']+)["\']', content)
                if m:
                    package_name = m.group(1)
            elif fname in ("build.gradle", "build.gradle.kts"):
                m = re.search(r'(?:namespace|applicationId)\s*=?\s*["\']([^"\']+)["\']', content)
                if m:
                    package_name = m.group(1)

            category = self.classify_file(path, content)
            if category == "UI":
                ui_layouts.append(path)
                if "<layout" in content:
                    has_databinding = True
            elif category == "RESOURCE":
                xml_resources.append(path)
            elif category == "LOGIC":
                logic_files.append(path)
                lower_name = fname.lower()
                if "viewmodel" in lower_name or "ViewModel" in content:
                    has_viewmodel = True
                if "repository" in lower_name or "Repository" in content:
                    has_repository = True
                if "presenter" in lower_name or "Presenter" in content:
                    has_presenter = True
                if "@Composable" in content:
                    has_compose = True
                if "Activity" in fname:
                    activities.append(fname)
                if "Fragment" in fname:
                    fragments.append(fname)
            elif category == "CONFIG" or ext in (".gradle", ".kts", ".properties"):
                build_files.append(path)

        # Infer Android Architecture Pattern
        if has_viewmodel and has_repository:
            architecture = "MVVM + Repository"
        elif has_viewmodel:
            architecture = "MVVM (ViewModel)"
        elif has_presenter:
            architecture = "MVP (Model-View-Presenter)"
        elif has_compose:
            architecture = "Jetpack Compose"
        else:
            architecture = "Standard Activity / XML"

        total_loc = sum(
            f.get("loc") if isinstance(f.get("loc"), int) else (f.get("content", "").count("\n") + 1 if f.get("content") else 0)
            for f in (files or [])
        )

        return {
            "package_name": package_name,
            "architecture": architecture,
            "build_system": build_system,
            "has_databinding": has_databinding,
            "has_compose": has_compose,
            "total_files": len(files or []),
            "total_loc": total_loc,
            "ui_layout_count": len(ui_layouts),
            "xml_resource_count": len(xml_resources),
            "logic_file_count": len(logic_files),
            "build_file_count": len(build_files),
            "directory_count": len(directories),
            "activities": activities[:10],
            "fragments": fragments[:10],
            "directories": sorted(directories)[:25],
        }