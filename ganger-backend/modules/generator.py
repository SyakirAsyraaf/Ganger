<<<<<<< HEAD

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
=======
# ganger-backend/modules/generator.py
import json
import os
import re
import sqlite3
import uuid
import zipfile
from datetime import datetime


class SwiftGenerator:
    """
    Handles Module 5: iOS Project Generation
    - UC-28 Generate iOS Project (Xcode .xcodeproj + SwiftPM + SwiftUI App entry point + Info.plist)
    - UC-29 Download Generated iOS Project (.zip archive)
    - UC-30 Re-run Migration (revisioned rebuilds)
    - UC-31 View Generated Project Details
    """

    def __init__(self, db_path=None, builds_dir=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.db_path = db_path or os.path.join(base_dir, "ganger.db")
        self.builds_dir = builds_dir or os.path.join(base_dir, "generated_builds")
        os.makedirs(self.builds_dir, exist_ok=True)
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS generated_projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_project_id INTEGER,
                    app_name TEXT NOT NULL,
                    bundle_id TEXT NOT NULL,
                    ios_target TEXT NOT NULL DEFAULT '17.0',
                    scope TEXT NOT NULL DEFAULT 'all',
                    revision INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'Ready',
                    entry_view TEXT NOT NULL DEFAULT 'ContentView',
                    total_files INTEGER NOT NULL DEFAULT 0,
                    total_loc INTEGER NOT NULL DEFAULT 0,
                    zip_path TEXT NOT NULL DEFAULT '',
                    summary_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS generated_project_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    generated_project_id INTEGER NOT NULL,
                    relative_path TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    folder_group TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    loc INTEGER NOT NULL DEFAULT 0,
                    content TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (generated_project_id) REFERENCES generated_projects(id) ON DELETE CASCADE
                )
                """
            )
            conn.commit()
>>>>>>> main

    def generate_view(self, view_name, swiftui_body, swift_logic=""):
        """Legacy helper used when generating a standalone single-view fallback."""
        clean_name = self._sanitize_app_name(view_name or "MainAppView")
        return f"""import SwiftUI

struct {clean_name}: View {{
{swift_logic if swift_logic else "    // Converted State & Properties"}

    var body: some View {{
<<<<<<< HEAD
{indented_body}
    }}
}}

// MARK: - Translated Logic and Business Models
{clean_logic}
=======
{swiftui_body if swiftui_body else '        Text("Migrated View")'}
    }}
}}

#Preview {{
    {clean_name}()
}}
"""

    def _sanitize_app_name(self, raw_name: str) -> str:
        cleaned = re.sub(r"[^a-zA-Z0-9]", "", raw_name or "MigratedIOSApp")
        if not cleaned:
            cleaned = "MigratedIOSApp"
        if not cleaned[0].isalpha():
            cleaned = "App" + cleaned
        return cleaned[0].upper() + cleaned[1:]

    def _sanitize_bundle_id(self, bundle_id: str, app_name: str) -> str:
        if bundle_id and bundle_id.strip():
            sanitized = re.sub(r"[^a-zA-Z0-9.-]", "", bundle_id.strip().lower())
            if "." in sanitized:
                return sanitized
        return f"com.ganger.{app_name.lower()}"

    def _pbx_id(self) -> str:
        return uuid.uuid4().hex[:24].upper()

    def _build_app_entry_swift(self, app_name: str, entry_view: str) -> str:
        return f"""//
//  {app_name}App.swift
//  Generated by Ganger Android-to-iOS Migration System (UC-28)
//

import SwiftUI

@main
struct {app_name}App: App {{
    var body: some Scene {{
        WindowGroup {{
            {entry_view}()
        }}
    }}
}}
"""

    def _build_fallback_content_view(self, app_name: str) -> str:
        return f"""//
//  ContentView.swift
//  Generated by Ganger Android-to-iOS Migration System
//

import SwiftUI

struct ContentView: View {{
    var body: some View {{
        NavigationStack {{
            VStack(spacing: 16) {{
                Image(systemName: "iphone.gen3")
                    .font(.system(size: 44))
                    .foregroundColor(.purple)
                Text("{app_name}")
                    .font(.title2.bold())
                Text("Migrated Android business logic and data services are ready in this Xcode project.")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal)
            }}
            .padding()
            .navigationTitle("{app_name}")
        }}
    }}
}}
>>>>>>> main

#Preview {{
    ContentView()
}}
"""
<<<<<<< HEAD
=======

    def _build_package_swift(self, app_name: str, ios_target: str) -> str:
        major_ver = str(ios_target or "17.0").split(".")[0]
        if major_ver not in ("15", "16", "17", "18"):
            major_ver = "17"
        return f"""// swift-tools-version: 5.9
// Generated by Ganger Android-to-iOS Migration System (UC-28)

import PackageDescription

let package = Package(
    name: "{app_name}",
    platforms: [
        .iOS(.v{major_ver})
    ],
    products: [
        .library(
            name: "{app_name}Core",
            targets: ["{app_name}"]
        )
    ],
    targets: [
        .target(
            name: "{app_name}",
            path: "{app_name}"
        )
    ]
)
"""

    def _build_info_plist(self, app_name: str, bundle_id: str, ios_target: str) -> str:
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>en</string>
    <key>CFBundleDisplayName</key>
    <string>{app_name}</string>
    <key>CFBundleExecutable</key>
    <string>$(EXECUTABLE_NAME)</string>
    <key>CFBundleIdentifier</key>
    <string>{bundle_id}</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>{app_name}</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSRequiresIPhoneOS</key>
    <true/>
    <key>MinimumOSVersion</key>
    <string>{ios_target}</string>
    <key>UILaunchScreen</key>
    <dict/>
    <key>UISupportedInterfaceOrientations</key>
    <array>
        <string>UIInterfaceOrientationPortrait</string>
        <string>UIInterfaceOrientationLandscapeLeft</string>
        <string>UIInterfaceOrientationLandscapeRight</string>
    </array>
</dict>
</plist>
"""

    def _build_xcode_pbxproj(self, app_name: str, bundle_id: str, ios_target: str, swift_rel_paths: list) -> str:
        project_id = self._pbx_id()
        main_group_id = self._pbx_id()
        app_group_id = self._pbx_id()
        products_group_id = self._pbx_id()
        product_ref_id = self._pbx_id()
        target_id = self._pbx_id()
        sources_phase_id = self._pbx_id()
        frameworks_phase_id = self._pbx_id()
        proj_cfg_list_id = self._pbx_id()
        proj_debug_id = self._pbx_id()
        proj_release_id = self._pbx_id()
        tgt_cfg_list_id = self._pbx_id()
        tgt_debug_id = self._pbx_id()
        tgt_release_id = self._pbx_id()

        build_file_lines = []
        file_ref_lines = [
            f'\t\t{product_ref_id} /* {app_name}.app */ = {{isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = {app_name}.app; sourceTree = BUILT_PRODUCTS_DIR; }};'
        ]
        group_children_lines = []
        source_build_entries = []

        for rel_path in swift_rel_paths:
            fname = os.path.basename(rel_path)
            fref = self._pbx_id()
            bfile = self._pbx_id()
            file_ref_lines.append(
                f'\t\t{fref} /* {fname} */ = {{isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = "{rel_path}"; sourceTree = SOURCE_ROOT; }};'
            )
            group_children_lines.append(f"\t\t\t\t{fref} /* {fname} */,")
            build_file_lines.append(
                f"\t\t{bfile} /* {fname} in Sources */ = {{isa = PBXBuildFile; fileRef = {fref} /* {fname} */; }};"
            )
            source_build_entries.append(f"\t\t\t\t{bfile} /* {fname} in Sources */,")

        return f"""// !$*UTF8*$!
{{
\tarchiveVersion = 1;
\tclasses = {{}};
\tobjectVersion = 56;
\tobjects = {{

/* Begin PBXBuildFile section */
{chr(10).join(build_file_lines)}
/* End PBXBuildFile section */

/* Begin PBXFileReference section */
{chr(10).join(file_ref_lines)}
/* End PBXFileReference section */

/* Begin PBXFrameworksBuildPhase section */
\t\t{frameworks_phase_id} /* Frameworks */ = {{
\t\t\tisa = PBXFrameworksBuildPhase;
\t\t\tbuildActionMask = 2147483647;
\t\t\tfiles = ();
\t\t\trunOnlyForDeploymentPostprocessing = 0;
\t\t}};
/* End PBXFrameworksBuildPhase section */

/* Begin PBXGroup section */
\t\t{main_group_id} = {{
\t\t\tisa = PBXGroup;
\t\t\tchildren = (
\t\t\t\t{app_group_id} /* {app_name} */,
\t\t\t\t{products_group_id} /* Products */,
\t\t\t);
\t\t\tsourceTree = "<group>";
\t\t}};
\t\t{app_group_id} /* {app_name} */ = {{
\t\t\tisa = PBXGroup;
\t\t\tchildren = (
{chr(10).join(group_children_lines)}
\t\t\t);
\t\t\tname = {app_name};
\t\t\tsourceTree = "<group>";
\t\t}};
\t\t{products_group_id} /* Products */ = {{
\t\t\tisa = PBXGroup;
\t\t\tchildren = (
\t\t\t\t{product_ref_id} /* {app_name}.app */,
\t\t\t);
\t\t\tname = Products;
\t\t\tsourceTree = "<group>";
\t\t}};
/* End PBXGroup section */

/* Begin PBXNativeTarget section */
\t\t{target_id} /* {app_name} */ = {{
\t\t\tisa = PBXNativeTarget;
\t\t\tbuildConfigurationList = {tgt_cfg_list_id} /* Build configuration list for PBXNativeTarget "{app_name}" */;
\t\t\tbuildPhases = (
\t\t\t\t{sources_phase_id} /* Sources */,
\t\t\t\t{frameworks_phase_id} /* Frameworks */,
\t\t\t);
\t\t\tbuildRules = ();
\t\t\tdependencies = ();
\t\t\tname = {app_name};
\t\t\tproductName = {app_name};
\t\t\tproductReference = {product_ref_id} /* {app_name}.app */;
\t\t\tproductType = "com.apple.product-type.application";
\t\t}};
/* End PBXNativeTarget section */

/* Begin PBXProject section */
\t\t{project_id} /* Project object */ = {{
\t\t\tisa = PBXProject;
\t\t\tattributes = {{
\t\t\t\tBuildIndependentTargetsInParallel = 1;
\t\t\t\tLastSwiftUpdateCheck = 1540;
\t\t\t\tLastUpgradeCheck = 1540;
\t\t\t}};
\t\t\tbuildConfigurationList = {proj_cfg_list_id} /* Build configuration list for PBXProject "{app_name}" */;
\t\t\tcompatibilityVersion = "Xcode 14.0";
\t\t\tdevelopmentRegion = en;
\t\t\thasScannedForEncodings = 0;
\t\t\tknownRegions = (
\t\t\t\ten,
\t\t\t\tBase,
\t\t\t);
\t\t\tmainGroup = {main_group_id};
\t\t\tproductRefGroup = {products_group_id} /* Products */;
\t\t\tprojectDirPath = "";
\t\t\tprojectRoot = "";
\t\t\ttargets = (
\t\t\t\t{target_id} /* {app_name} */,
\t\t\t);
\t\t}};
/* End PBXProject section */

/* Begin PBXSourcesBuildPhase section */
\t\t{sources_phase_id} /* Sources */ = {{
\t\t\tisa = PBXSourcesBuildPhase;
\t\t\tbuildActionMask = 2147483647;
\t\t\tfiles = (
{chr(10).join(source_build_entries)}
\t\t\t);
\t\t\trunOnlyForDeploymentPostprocessing = 0;
\t\t}};
/* End PBXSourcesBuildPhase section */

/* Begin XCBuildConfiguration section */
\t\t{proj_debug_id} /* Debug */ = {{
\t\t\tisa = XCBuildConfiguration;
\t\t\tbuildSettings = {{
\t\t\t\tIPHONEOS_DEPLOYMENT_TARGET = {ios_target};
\t\t\t\tSDKROOT = iphoneos;
\t\t\t\tSWIFT_VERSION = 5.0;
\t\t\t}};
\t\t\tname = Debug;
\t\t}};
\t\t{proj_release_id} /* Release */ = {{
\t\t\tisa = XCBuildConfiguration;
\t\t\tbuildSettings = {{
\t\t\t\tIPHONEOS_DEPLOYMENT_TARGET = {ios_target};
\t\t\t\tSDKROOT = iphoneos;
\t\t\t\tSWIFT_VERSION = 5.0;
\t\t\t}};
\t\t\tname = Release;
\t\t}};
\t\t{tgt_debug_id} /* Debug */ = {{
\t\t\tisa = XCBuildConfiguration;
\t\t\tbuildSettings = {{
\t\t\t\tGENERATE_INFOPLIST_FILE = YES;
\t\t\t\tINFOPLIST_FILE = {app_name}/Info.plist;
\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = {bundle_id};
\t\t\t\tPRODUCT_NAME = "$(TARGET_NAME)";
\t\t\t\tSWIFT_VERSION = 5.0;
\t\t\t}};
\t\t\tname = Debug;
\t\t}};
\t\t{tgt_release_id} /* Release */ = {{
\t\t\tisa = XCBuildConfiguration;
\t\t\tbuildSettings = {{
\t\t\t\tGENERATE_INFOPLIST_FILE = YES;
\t\t\t\tINFOPLIST_FILE = {app_name}/Info.plist;
\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = {bundle_id};
\t\t\t\tPRODUCT_NAME = "$(TARGET_NAME)";
\t\t\t\tSWIFT_VERSION = 5.0;
\t\t\t}};
\t\t\tname = Release;
\t\t}};
/* End XCBuildConfiguration section */

/* Begin XCConfigurationList section */
\t\t{proj_cfg_list_id} /* Build configuration list for PBXProject "{app_name}" */ = {{
\t\t\tisa = XCConfigurationList;
\t\t\tbuildConfigurations = (
\t\t\t\t{proj_debug_id} /* Debug */,
\t\t\t\t{proj_release_id} /* Release */,
\t\t\t);
\t\t\tdefaultConfigurationIsVisible = 0;
\t\t\tdefaultConfigurationName = Release;
\t\t}};
\t\t{tgt_cfg_list_id} /* Build configuration list for PBXNativeTarget "{app_name}" */ = {{
\t\t\tisa = XCConfigurationList;
\t\t\tbuildConfigurations = (
\t\t\t\t{tgt_debug_id} /* Debug */,
\t\t\t\t{tgt_release_id} /* Release */,
\t\t\t);
\t\t\tdefaultConfigurationIsVisible = 0;
\t\t\tdefaultConfigurationName = Release;
\t\t}};
/* End XCConfigurationList section */
\t}};
\trootObject = {project_id} /* Project object */;
}}
"""

    def _build_readme(self, app_name: str, bundle_id: str, ios_target: str, scope: str, files: list) -> str:
        file_list_md = "\n".join(f"- `{f['relative_path']}` ({f['folder_group']})" for f in files)
        return f"""# {app_name} (Generated iOS Project)

Generated automatically by **Ganger — Android-to-iOS Migration System**.

## Project Configuration
- **App Name:** `{app_name}`
- **Bundle Identifier:** `{bundle_id}`
- **Deployment Target:** `iOS {ios_target}+`
- **Translation Scope:** `{scope}`
- **Total Generated Files:** `{len(files)}`

## Opening in Xcode
1. Extract this archive.
2. Double-click `{app_name}.xcodeproj` (or open `Package.swift` directly in Xcode 15+).
3. Select an iPhone simulator target (e.g., **iPhone 15 Pro**) and press **Cmd + R** to build and run.

## Generated Project Structure
{file_list_md}
"""

    # =========================================================
    # UC-28: Generate iOS Project
    # =========================================================
    def generate_ios_project(
        self,
        app_name: str,
        converted_files: list,
        bundle_id: str = "",
        ios_target: str = "17.0",
        scope: str = "all",
        source_project_id=None,
        revision: int = 1,
    ) -> dict:
        if not converted_files:
            raise ValueError("No translated Swift files available to generate an iOS project.")

        clean_app = self._sanitize_app_name(app_name)
        clean_bundle = self._sanitize_bundle_id(bundle_id, clean_app)
        clean_target = str(ios_target or "17.0").strip()

        packaged_files = []
        seen_paths = set()
        ui_view_names = []

        def add_file(rel_path: str, folder_group: str, file_type: str, content: str):
            norm = rel_path.replace("\\", "/")
            if norm in seen_paths:
                base, ext = os.path.splitext(norm)
                idx = 2
                while f"{base}_{idx}{ext}" in seen_paths:
                    idx += 1
                norm = f"{base}_{idx}{ext}"
            seen_paths.add(norm)
            loc = content.count("\n") + 1 if content else 0
            packaged_files.append(
                {
                    "relative_path": norm,
                    "file_name": os.path.basename(norm),
                    "folder_group": folder_group,
                    "file_type": file_type,
                    "loc": loc,
                    "content": content,
                }
            )

        # 1. Place translated files into canonical Xcode groups
        for item in converted_files:
            swift_name = os.path.basename(item.get("swift_name") or "MigratedFile.swift")
            swift_code = item.get("swift_code") or "// Empty generated file"
            category = item.get("category") or "Business Logic"
            layer = item.get("layer") or ""

            if category == "UI Layout" or layer == "frontend":
                if not swift_name.endswith(".swift"):
                    swift_name += ".swift"
                struct_match = re.search(r"\bstruct\s+(\w+)\s*:\s*View\b", swift_code)
                if struct_match:
                    ui_view_names.append(struct_match.group(1))
                else:
                    ui_view_names.append(swift_name.replace(".swift", ""))
                add_file(f"{clean_app}/Views/{swift_name}", "Views", "swift", swift_code)

            elif category == "Backend & Data" or layer == "backend":
                if not swift_name.endswith(".swift"):
                    swift_name += ".swift"
                add_file(f"{clean_app}/Services/{swift_name}", "Services", "swift", swift_code)

            elif category == "Business Logic" or layer == "logic":
                if not swift_name.endswith(".swift"):
                    swift_name += ".swift"
                add_file(f"{clean_app}/ViewModels/{swift_name}", "ViewModels", "swift", swift_code)

            elif category == "Configuration":
                add_file(f"{clean_app}/Resources/{swift_name}", "Resources", "plist", swift_code)

            else:
                if swift_name == "Package.swift":
                    continue
                add_file(f"{clean_app}/Config/{swift_name}", "Config", "swift", swift_code)

        # 2. Ensure a root SwiftUI View exists for the @main App entry point
        if ui_view_names:
            # Prefer Main / ActivityMain / Home view if present
            preferred = next(
                (v for v in ui_view_names if any(k in v.lower() for k in ("main", "home", "dashboard", "login"))),
                ui_view_names[0],
            )
            entry_view = preferred
        else:
            entry_view = "ContentView"
            add_file(
                f"{clean_app}/Views/ContentView.swift",
                "Views",
                "swift",
                self._build_fallback_content_view(clean_app),
            )

        # 3. Add SwiftUI @main App entry point, Info.plist, Package.swift, Xcode project & README
        add_file(
            f"{clean_app}/{clean_app}App.swift",
            "App Entry",
            "swift",
            self._build_app_entry_swift(clean_app, entry_view),
        )
        add_file(
            f"{clean_app}/Info.plist",
            "Configuration",
            "plist",
            self._build_info_plist(clean_app, clean_bundle, clean_target),
        )
        add_file(
            "Package.swift",
            "SwiftPM Manifest",
            "swift",
            self._build_package_swift(clean_app, clean_target),
        )

        swift_sources_for_xcode = [
            f["relative_path"]
            for f in packaged_files
            if f["relative_path"].startswith(f"{clean_app}/") and f["relative_path"].endswith(".swift")
        ]
        add_file(
            f"{clean_app}.xcodeproj/project.pbxproj",
            "Xcode Project",
            "pbxproj",
            self._build_xcode_pbxproj(clean_app, clean_bundle, clean_target, swift_sources_for_xcode),
        )
        add_file(
            "README.md",
            "Documentation",
            "md",
            self._build_readme(clean_app, clean_bundle, clean_target, scope, packaged_files),
        )

        # 4. Write ZIP archive to disk for UC-29 Download
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        zip_filename = f"{clean_app}_iOS_v{revision}_{timestamp}.zip"
        zip_full_path = os.path.join(self.builds_dir, zip_filename)

        with zipfile.ZipFile(zip_full_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for pf in packaged_files:
                zf.writestr(f"{clean_app}_iOS/{pf['relative_path']}", pf["content"])

        total_loc = sum(f["loc"] for f in packaged_files)
        summary = {
            "views_count": sum(1 for f in packaged_files if f["folder_group"] == "Views"),
            "viewmodels_count": sum(1 for f in packaged_files if f["folder_group"] == "ViewModels"),
            "services_count": sum(1 for f in packaged_files if f["folder_group"] == "Services"),
            "resources_count": sum(
                1 for f in packaged_files if f["folder_group"] in ("Resources", "Configuration", "Config")
            ),
            "swift_files_count": sum(1 for f in packaged_files if f["file_type"] == "swift"),
            "zip_filename": zip_filename,
        }

        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        with self._get_conn() as conn:
            cursor = conn.execute(
                """
                INSERT INTO generated_projects (
                    source_project_id, app_name, bundle_id, ios_target, scope,
                    revision, status, entry_view, total_files, total_loc,
                    zip_path, summary_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'Ready', ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_project_id,
                    clean_app,
                    clean_bundle,
                    clean_target,
                    scope,
                    revision,
                    entry_view,
                    len(packaged_files),
                    total_loc,
                    zip_full_path,
                    json.dumps(summary),
                    now,
                ),
            )
            gen_id = cursor.lastrowid

            conn.executemany(
                """
                INSERT INTO generated_project_files (
                    generated_project_id, relative_path, file_name, folder_group, file_type, loc, content
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        gen_id,
                        pf["relative_path"],
                        pf["file_name"],
                        pf["folder_group"],
                        pf["file_type"],
                        pf["loc"],
                        pf["content"],
                    )
                    for pf in packaged_files
                ],
            )
            conn.commit()

        return self.get_generated_project(gen_id, include_content=True)

    # =========================================================
    # UC-31: View Generated Project Details
    # =========================================================
    def list_generated_projects(self) -> list:
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM generated_projects ORDER BY id DESC").fetchall()

        results = []
        for row in rows:
            results.append(
                {
                    "id": row["id"],
                    "source_project_id": row["source_project_id"],
                    "app_name": row["app_name"],
                    "bundle_id": row["bundle_id"],
                    "ios_target": row["ios_target"],
                    "scope": row["scope"],
                    "revision": row["revision"],
                    "status": row["status"],
                    "entry_view": row["entry_view"],
                    "total_files": row["total_files"],
                    "total_loc": row["total_loc"],
                    "summary": json.loads(row["summary_json"] or "{}"),
                    "created_at": row["created_at"],
                }
            )
        return results

    def get_generated_project(self, gen_id: int, include_content: bool = True) -> dict:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM generated_projects WHERE id = ?", (gen_id,)).fetchone()
            if not row:
                raise LookupError("Generated iOS project build not found.")

            file_rows = conn.execute(
                "SELECT * FROM generated_project_files WHERE generated_project_id = ? ORDER BY relative_path ASC",
                (gen_id,),
            ).fetchall()

        files = []
        for fr in file_rows:
            entry = {
                "id": fr["id"],
                "relative_path": fr["relative_path"],
                "file_name": fr["file_name"],
                "folder_group": fr["folder_group"],
                "file_type": fr["file_type"],
                "loc": fr["loc"],
            }
            if include_content:
                entry["content"] = fr["content"]
            files.append(entry)

        return {
            "id": row["id"],
            "source_project_id": row["source_project_id"],
            "app_name": row["app_name"],
            "bundle_id": row["bundle_id"],
            "ios_target": row["ios_target"],
            "scope": row["scope"],
            "revision": row["revision"],
            "status": row["status"],
            "entry_view": row["entry_view"],
            "total_files": row["total_files"],
            "total_loc": row["total_loc"],
            "zip_path": row["zip_path"],
            "summary": json.loads(row["summary_json"] or "{}"),
            "created_at": row["created_at"],
            "files": files,
        }

    # =========================================================
    # UC-29: Download Generated iOS Project ZIP
    # =========================================================
    def get_zip_archive_path(self, gen_id: int) -> tuple:
        proj = self.get_generated_project(gen_id, include_content=True)
        zip_path = proj.get("zip_path") or ""
        download_name = f"{proj['app_name']}_iOS_v{proj['revision']}.zip"

        if zip_path and os.path.exists(zip_path):
            return zip_path, download_name

        # Reconstruct ZIP on the fly if file was cleaned up
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        rebuilt_path = os.path.join(self.builds_dir, f"{proj['app_name']}_iOS_v{proj['revision']}_{timestamp}.zip")
        with zipfile.ZipFile(rebuilt_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for pf in proj.get("files", []):
                zf.writestr(f"{proj['app_name']}_iOS/{pf['relative_path']}", pf.get("content", ""))

        with self._get_conn() as conn:
            conn.execute("UPDATE generated_projects SET zip_path = ? WHERE id = ?", (rebuilt_path, gen_id))
            conn.commit()

        return rebuilt_path, download_name
>>>>>>> main
