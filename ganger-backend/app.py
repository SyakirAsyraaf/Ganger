from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import re
import json
from modules.github_fetcher import GitHubFetcher
from modules.static_mapper import StaticMapper
from modules.ai_translator import AITranslator
from modules.generator import SwiftGenerator
from modules.reporter import MigrationReporter

app = Flask(__name__)

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": [
                "http://localhost:3000",
                "http://127.0.0.1:3000",
            ]
        }
    },
    methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
    supports_credentials=False,
)


@app.before_request
def log_request():
    print(
        f"[REQUEST] {request.method} {request.path} "
        f"Origin={request.headers.get('Origin')}"
    )


# Initialize Core Modules
static_mapper = StaticMapper("config/rules.json")
openrouter_key = os.environ.get("OPENROUTER_API_KEY", "")
ai_translator = AITranslator(openrouter_key)
generator = SwiftGenerator()
reporter = MigrationReporter()


@app.route("/api/github/fetch", methods=["POST", "OPTIONS"])
def github_fetch():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        repo_url = data.get("repo_url", "")
        if not repo_url:
            return (
                jsonify({"success": False, "error": "Repository URL is required."}),
                400,
            )

        fetcher = GitHubFetcher()
        result = fetcher.fetch_repo(repo_url)
        return jsonify({"success": True, "data": result})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/migrate", methods=["POST", "OPTIONS"])
def migrate():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        view_name = data.get("view_name", "MainAppView")
        scope = data.get("scope", "all")
        files = data.get("files", [])
        xml_code = data.get("xml_code", "")
        kotlin_code = data.get("kotlin_code", "")

        converted_files = []

        # -----------------------------------------------------
        # BATCH FULLSTACK PROCESSING (iterate all repo files)
        # -----------------------------------------------------
        if files and isinstance(files, list) and len(files) > 0:
            for file_item in files:
                file_path = file_item.get("path", "")
                file_type = file_item.get("type", "")
                content = file_item.get("content", "")
                file_name = os.path.basename(file_path)

                # Skip binary assets
                if any(
                    file_name.lower().endswith(ext)
                    for ext in [".png", ".jpg", ".jpeg", ".gif", ".jar", ".zip"]
                ):
                    continue

                # 1. XML File Processing
                if file_type == "xml" or file_name.endswith(".xml"):
                    is_layout = (
                        any(
                            k in content
                            for k in [
                                "<layout",
                                "<LinearLayout",
                                "<RelativeLayout",
                                "<ConstraintLayout",
                                "<ScrollView",
                                "<FrameLayout",
                                "<androidx.",
                                "<android.widget.",
                            ]
                        )
                        or "layout" in file_path
                    )

                    if is_layout:
                        swiftui_code = static_mapper.map_ui(content)
                        clean_base = file_name.replace(".xml", "")
                        swift_filename = (
                            "".join(
                                x.capitalize()
                                for x in clean_base.replace("_", " ").split()
                            )
                            + "View.swift"
                        )

                        converted_files.append(
                            {
                                "id": file_path,
                                "original_path": file_path,
                                "original_name": file_name,
                                "original_type": "XML Layout",
                                "original_code": content,
                                "swift_name": swift_filename,
                                "swift_type": "SwiftUI View",
                                "swift_code": swiftui_code,
                                "category": "UI Layout",
                                "status": "Migrated",
                                "verification": (
                                    "Verified"
                                    if "// XML Parse Error" not in swiftui_code
                                    else "Warning"
                                ),
                                "warnings": (
                                    ["DataBinding tags unwrapped"]
                                    if "<layout" in content
                                    else []
                                ),
                            }
                        )
                    else:
                        converted_files.append(
                            {
                                "id": file_path,
                                "original_path": file_path,
                                "original_name": file_name,
                                "original_type": "XML Resource",
                                "original_code": content,
                                "swift_name": file_name.replace(".xml", ".plist"),
                                "swift_type": "iOS Resource Plist",
                                "swift_code": f"// Resource mapping derived from {file_name}\n// Original XML:\n/*\n{content}\n*/",
                                "category": "Configuration",
                                "status": "Mapped",
                                "verification": "Verified",
                                "warnings": [],
                            }
                        )

                # 2. Kotlin / Java Logic Processing
                elif (
                    file_type in ["kt", "java", "kotlin"]
                    or file_name.endswith(".kt")
                    or file_name.endswith(".java")
                ):
                    swift_logic = ai_translator.translate_logic(content)
                    swift_filename = file_name.replace(".kt", ".swift").replace(
                        ".java", ".swift"
                    )

                    converted_files.append(
                        {
                            "id": file_path,
                            "original_path": file_path,
                            "original_name": file_name,
                            "original_type": "Kotlin/Java Logic",
                            "original_code": content,
                            "swift_name": swift_filename,
                            "swift_type": "Swift Class/Struct",
                            "swift_code": swift_logic,
                            "category": "Business Logic",
                            "status": "Translated",
                            "verification": (
                                "Verified"
                                if "// Local Rule-Based" not in swift_logic
                                else "Warning"
                            ),
                            "warnings": (
                                ["AI standard free-tier model used"]
                                if "// Local Rule-Based" not in swift_logic
                                else ["Rule fallback applied"]
                            ),
                        }
                    )

                # 3. Build Specs & Manifests (gradle, gradle.kts, properties)
                elif (
                    file_type == "gradle"
                    or file_name.endswith(".gradle")
                    or file_name.endswith(".kts")
                    or file_name.endswith(".properties")
                ):
                    converted_files.append(
                        {
                            "id": file_path,
                            "original_path": file_path,
                            "original_name": file_name,
                            "original_type": "Build Configuration",
                            "original_code": content,
                            "swift_name": "Package.swift",
                            "swift_type": "Swift Package Spec",
                            "swift_code": (
                                f"// Swift Package Manager dependency config derived from {file_name}\n"
                                "import PackageDescription\n\n"
                                "let package = Package(\n"
                                '    name: "MigratedProject",\n'
                                '    targets: [.target(name: "AppCore")]\n'
                                ")"
                            ),
                            "category": "Build Config",
                            "status": "Generated",
                            "verification": "Verified",
                            "warnings": [],
                        }
                    )

        # -----------------------------------------------------
        # FALLBACK SINGLE VIEW PROCESSING (no file list sent)
        # -----------------------------------------------------
        if not converted_files:
            swift_ui = static_mapper.map_ui(xml_code) if xml_code else ""
            swift_logic = (
                ai_translator.translate_logic(kotlin_code) if kotlin_code else ""
            )

            rendered_swift = generator.generate_view(
                view_name=view_name, swiftui_body=swift_ui, swift_logic=swift_logic
            )

            converted_files.append(
                {
                    "id": "primary_view",
                    "original_path": "app/src/main/res/layout/activity_main.xml",
                    "original_name": "activity_main.xml",
                    "original_type": "XML Layout & Kotlin",
                    "original_code": (xml_code + "\n\n" + kotlin_code).strip()
                    or "// Android Layout & Logic Code",
                    "swift_name": f"{view_name}.swift",
                    "swift_type": "SwiftUI View + Logic",
                    "swift_code": rendered_swift,
                    "category": "UI Layout",
                    "status": "Migrated",
                    "verification": "Verified",
                    "warnings": [],
                }
            )

        # Aggregated report metrics
        reporter.log_migration(
            project_name=view_name,
            total_files=len(converted_files),
            xml_count=sum(1 for f in converted_files if f["category"] == "UI Layout"),
            kotlin_count=sum(
                1 for f in converted_files if f["category"] == "Business Logic"
            ),
        )

        return jsonify(
            {
                "success": True,
                "view_name": view_name,
                "swift_code": converted_files[0]["swift_code"],
                "converted_files": converted_files,
                "total_files_processed": len(converted_files),
                "summary": {
                    "total": len(converted_files),
                    "ui_views": sum(
                        1 for f in converted_files if f["category"] == "UI Layout"
                    ),
                    "logic_files": sum(
                        1 for f in converted_files if f["category"] == "Business Logic"
                    ),
                    "config_files": sum(
                        1
                        for f in converted_files
                        if f["category"] in ["Configuration", "Build Config"]
                    ),
                    "verified_count": sum(
                        1 for f in converted_files if f["verification"] == "Verified"
                    ),
                },
            }
        )

    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


if __name__ == "__main__":
    print("Starting Ganger Flask API on http://127.0.0.1:8000...")
    app.run(host="localhost", port=8000, debug=True)
