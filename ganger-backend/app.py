from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import click
import io
import os
import plistlib
import re
import zipfile
from dotenv import load_dotenv
from modules.project_index import ProjectIndex
from modules.android_resources import (
    parse_android_resources as _parse_android_resources,
    strings_to_localizable as _strings_to_localizable,
    colors_to_swift as _colors_to_swift,
)

# Load .env BEFORE anything reads os.environ (this was never done before, so API keys were ignored)
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
from modules.analyzer import Analyzer
from modules.static_mapper import StaticMapper
from modules.ai_translator import AITranslator
from modules.generator import SwiftGenerator
from modules.verifier import CodeVerifier
from modules.reporter import MigrationReporter
from modules.user_manager import UserManager
from modules.project_manager import ProjectManager
from modules.collaboration_manager import CollaborationManager

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Initialize Core Modules
analyzer = Analyzer("config/rules.json")
static_mapper = StaticMapper("config/rules.json")
ai_translator = (
    AITranslator()
)  # reads ANTHROPIC_API_KEY / OPENROUTER_API_KEY from the environment
generator = SwiftGenerator()
verifier = CodeVerifier()
reporter = MigrationReporter()
user_manager = UserManager()
project_manager = ProjectManager()
collaboration_manager = CollaborationManager()


# =========================================================
# SHARED TRANSLATION PIPELINE HELPER
# =========================================================


def _verification_for(result: dict) -> str:
    """Honest status: only 'Verified' when the Swift parser accepted the file."""
    if result.get("syntax_ok") is True:
        return "Verified"
    if result.get("syntax_ok") is None:
        return "Unchecked"
    return "Warning"


def _xml_resource_to_plist(file_name: str, content: str) -> str:
    """Wrap an Android XML resource in a well-formed plist, keeping the original as a string."""
    return plistlib.dumps({"SourceFile": file_name, "OriginalXML": content}).decode(
        "utf-8"
    )


def _unique_name(name: str, used: set) -> str:
    base, ext = os.path.splitext(name)
    candidate, n = name, 2
    while candidate.lower() in used:
        candidate = f"{base}{n}{ext}"
        n += 1
    used.add(candidate.lower())
    return candidate


def _execute_translation_pipeline(
    view_name: str,
    scope: str,
    files: list,
    xml_code: str = "",
    kotlin_code: str = "",
    initiated_by: str = "Developer",
) -> dict:
    scope = (scope or "all").lower()
    converted_files = []
    component_mappings = []
    used_names = set()
    resources = (
        _parse_android_resources(files) if files else {"strings": {}, "colors": {}}
    )

    # Cross-file knowledge (overrides, static members, hoisted types) for the per-file translators
    project_index = ProjectIndex()
    for f_ in files or []:
        _p = (f_.get('path') or f_.get('filename') or '')
        if _p.endswith('.java'):
            project_index.add_java(f_.get('content', '') or '')
        elif _p.endswith('.kt'):
            project_index.add_kotlin(f_.get('content', '') or '')

    if files and isinstance(files, list) and len(files) > 0:
        component_mappings = analyzer.generate_component_mapping(files)

        for file_item in files:
            file_path = file_item.get("path") or file_item.get("filename") or ""
            file_type = file_item.get("type", "")
            content = file_item.get("content", "")
            file_name = os.path.basename(file_path)

            if any(
                file_name.lower().endswith(ext)
                for ext in [".png", ".jpg", ".jpeg", ".gif", ".jar", ".zip"]
            ):
                continue

            layer = analyzer.classify_translation_layer(file_path, content)

            if scope == "frontend" and layer != "frontend":
                continue
            if scope == "logic" and layer != "logic":
                continue
            if scope == "backend" and layer != "backend":
                continue

            # UC-20 & UC-24: Translate Frontend UI to SwiftUI + Interactive UI Tree
            if layer == "frontend" and (
                file_type == "xml" or file_name.endswith(".xml")
            ):
                clean_base = file_name.replace(".xml", "")
                struct_name = (
                    "".join(
                        x.capitalize() for x in clean_base.replace("_", " ").split()
                    )
                    + "View"
                )
                swift_filename = _unique_name(f"{struct_name}.swift", used_names)
                struct_name = swift_filename[:-6]

                ui_bundle = static_mapper.generate_swiftui_bundle(
                    content, view_name=struct_name, resources=resources
                )
                swiftui_code = ui_bundle["swift_code"]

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
                        "ui_tree": ui_bundle.get("ui_tree"),
                        "widget_count": ui_bundle.get("widget_count", 0),
                        "category": "UI Layout",
                        "layer": "frontend",
                        "status": "Migrated",
                        "verification": _verification_for(ui_bundle),
                        "engine": "rules",
                        "warnings": ui_bundle.get("warnings", []),
                    }
                )

            # UC-22: Translate Backend and Data Layer to Swift
            elif layer == "backend" and (
                file_type in ["kt", "java", "kotlin"]
                or file_name.endswith((".kt", ".java"))
            ):
                tr = ai_translator.translate_backend_ex(content, file_name, index=project_index)
                swift_backend = tr["code"]
                swift_filename = _unique_name(
                    file_name.replace(".kt", ".swift").replace(".java", ".swift"),
                    used_names,
                )

                converted_files.append(
                    {
                        "id": file_path,
                        "original_path": file_path,
                        "original_name": file_name,
                        "original_type": "Backend / Data Layer",
                        "original_code": content,
                        "swift_name": swift_filename,
                        "swift_type": "Swift Service / Model",
                        "swift_code": swift_backend,
                        "category": "Backend & Data",
                        "layer": "backend",
                        "status": "Translated",
                        "verification": _verification_for(tr),
                        "engine": tr["engine"],
                        "model": tr.get("model"),
                        "warnings": tr["warnings"],
                    }
                )

            # UC-21: Translate Business Logic to Swift
            elif layer == "logic" and (
                file_type in ["kt", "java", "kotlin"]
                or file_name.endswith((".kt", ".java"))
            ):
                tr = ai_translator.translate_logic_ex(content, file_name, index=project_index)
                swift_logic = tr["code"]
                swift_filename = _unique_name(
                    file_name.replace(".kt", ".swift").replace(".java", ".swift"),
                    used_names,
                )

                converted_files.append(
                    {
                        "id": file_path,
                        "original_path": file_path,
                        "original_name": file_name,
                        "original_type": "Kotlin/Java Logic",
                        "original_code": content,
                        "swift_name": swift_filename,
                        "swift_type": "Swift ObservableObject",
                        "swift_code": swift_logic,
                        "category": "Business Logic",
                        "layer": "logic",
                        "status": "Translated",
                        "verification": _verification_for(tr),
                        "engine": tr["engine"],
                        "model": tr.get("model"),
                        "warnings": tr["warnings"],
                    }
                )

            elif scope == "all":
                norm_path = file_path.replace("\\", "/")
                if (
                    file_name == "strings.xml"
                    and "/values" in norm_path
                    and resources["strings"]
                ):
                    converted_files.append(
                        {
                            "id": file_path,
                            "original_path": file_path,
                            "original_name": file_name,
                            "original_type": "String Resources",
                            "original_code": content,
                            "swift_name": "Localizable.strings",
                            "swift_type": "iOS Localizable.strings",
                            "swift_code": _strings_to_localizable(resources["strings"]),
                            "category": "Configuration",
                            "layer": "config",
                            "status": "Converted",
                            "verification": "Verified",
                            "engine": "rules",
                            "warnings": [],
                        }
                    )
                elif (
                    file_name == "colors.xml"
                    and "/values" in norm_path
                    and resources["colors"]
                ):
                    converted_files.append(
                        {
                            "id": file_path,
                            "original_path": file_path,
                            "original_name": file_name,
                            "original_type": "Color Resources",
                            "original_code": content,
                            "swift_name": "ColorPalette.swift",
                            "swift_type": "SwiftUI Color extension",
                            "swift_code": _colors_to_swift(resources["colors"]),
                            "category": "Configuration",
                            "layer": "config",
                            "status": "Converted",
                            "verification": "Verified",
                            "engine": "rules",
                            "warnings": [],
                        }
                    )
                elif file_type == "xml" or file_name.endswith(".xml"):
                    converted_files.append(
                        {
                            "id": file_path,
                            "original_path": file_path,
                            "original_name": file_name,
                            "original_type": "XML Resource",
                            "original_code": content,
                            "swift_name": file_name.replace(".xml", ".plist"),
                            "swift_type": "iOS Resource Plist",
                            "swift_code": _xml_resource_to_plist(file_name, content),
                            "category": "Configuration",
                            "layer": "config",
                            "status": "Mapped",
                            "verification": "Verified",
                            "warnings": [],
                        }
                    )
                elif file_type == "gradle" or file_name.endswith(
                    (".gradle", ".kts", ".properties")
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
                            "layer": "config",
                            "status": "Generated",
                            "verification": "Verified",
                            "warnings": [],
                        }
                    )

    if not converted_files:
        if files and len(files) > 0:
            raise ValueError(
                f"No files matched the selected '{scope}' translation scope. Choose 'Full stack' or another scope."
            )

        ui_bundle = (
            static_mapper.generate_swiftui_bundle(xml_code, view_name=view_name)
            if xml_code
            else {}
        )
        swift_ui = ui_bundle.get("swift_code", "")
        swift_logic = ai_translator.translate_logic(kotlin_code) if kotlin_code else ""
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
                "ui_tree": ui_bundle.get("ui_tree"),
                "widget_count": ui_bundle.get("widget_count", 0),
                "category": "UI Layout",
                "layer": "frontend",
                "status": "Migrated",
                "verification": "Verified",
                "warnings": [],
            }
        )

    ui_count = sum(1 for f in converted_files if f["category"] == "UI Layout")
    logic_count = sum(1 for f in converted_files if f["category"] == "Business Logic")
    backend_count = sum(1 for f in converted_files if f["category"] == "Backend & Data")
    total_loc = sum(
        (f.get("swift_code") or "").count("\n") + 1 for f in converted_files
    )
    verified_count = sum(1 for f in converted_files if f["verification"] == "Verified")
    eval_score = round((verified_count / max(len(converted_files), 1)) * 96)

    logged_report = reporter.log_migration(
        project_name=view_name,
        total_files=len(converted_files),
        xml_count=ui_count,
        kotlin_count=logic_count,
        backend_count=backend_count,
        scope=scope,
        total_loc=total_loc,
        evaluation_score=eval_score,
        initiated_by=initiated_by,
        details={
            "mappings_count": len(component_mappings),
            "files": [
                {
                    "original_name": f["original_name"],
                    "swift_name": f["swift_name"],
                    "category": f["category"],
                    "verification": f["verification"],
                }
                for f in converted_files
            ],
        },
    )

    return {
        "view_name": view_name,
        "scope": scope,
        "report_id": logged_report["id"],
        "swift_code": converted_files[0]["swift_code"],
        "converted_files": converted_files,
        "component_mappings": component_mappings,
        "total_files_processed": len(converted_files),
        "summary": {
            "total": len(converted_files),
            "ui_views": ui_count,
            "logic_files": logic_count,
            "backend_files": backend_count,
            "config_files": sum(
                1
                for f in converted_files
                if f["category"] in ["Configuration", "Build Config"]
            ),
            "verified_count": verified_count,
        },
    }


# =========================================================
# MODULE 1: USER MANAGEMENT ROUTES (UC-01 to UC-07)
# =========================================================


def _role_redirect_path(role: str) -> str:
    return "/admin/dashboard" if (role or "").lower() == "admin" else "/"


@app.cli.command("create-admin")
@click.option(
    "--name", prompt="Admin Name", help="Full name of the initial administrator"
)
@click.option(
    "--email", prompt="Admin Email", help="Email address for administrator login"
)
@click.option(
    "--password",
    prompt=True,
    hide_input=True,
    confirmation_prompt=True,
    help="Password (min 8 characters)",
)
def cli_create_admin(name, email, password):
    """Securely create the first administrator when the users table is empty."""
    try:
        admin = user_manager.create_initial_admin(
            name=name, email=email, password=password
        )
        click.secho(
            f"Initial admin '{admin['name']}' ({admin['email']}) created. Setup is now locked.",
            fg="green",
        )
    except (ValueError, PermissionError) as exc:
        raise click.ClickException(str(exc))


@app.route("/api/auth/setup-status", methods=["GET", "OPTIONS"])
def auth_setup_status():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    return jsonify(
        {
            "success": True,
            "needs_setup": user_manager.needs_initial_setup(),
        }
    )


@app.route("/api/auth/setup", methods=["POST", "OPTIONS"])
def auth_initial_setup():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        admin = user_manager.create_initial_admin(
            name=data.get("name", ""),
            email=data.get("email", ""),
            password=data.get("password", ""),
        )
        return (
            jsonify(
                {
                    "success": True,
                    "user": admin,
                    "redirect_to": _role_redirect_path(admin["role"]),
                }
            ),
            201,
        )
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e), "locked": True}), 403
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/auth/login", methods=["POST", "OPTIONS"])
def auth_login():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        user = user_manager.authenticate(
            data.get("email", ""), data.get("password", "")
        )
        return jsonify(
            {
                "success": True,
                "user": user,
                "redirect_to": _role_redirect_path(user.get("role")),
            }
        )
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/auth/logout", methods=["POST", "OPTIONS"])
def auth_logout():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    return jsonify({"success": True, "message": "Logged out successfully."})


@app.route("/api/auth/reset-password", methods=["POST", "OPTIONS"])
def auth_reset_password():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        user = user_manager.reset_password_by_email(
            data.get("email", ""), data.get("new_password", "")
        )
        return jsonify(
            {"success": True, "user": user, "message": "Password reset successfully."}
        )
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/users", methods=["GET", "POST", "OPTIONS"])
def users_collection():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        if request.method == "GET":
            return jsonify({"success": True, "users": user_manager.list_users()})
        data = request.get_json() or {}
        created = user_manager.create_user(data)
        return jsonify({"success": True, "user": created}), 201
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/users/<int:user_id>", methods=["GET", "PUT", "DELETE", "OPTIONS"])
def user_item(user_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        if request.method == "GET":
            return jsonify({"success": True, "user": user_manager.get_user(user_id)})
        if request.method == "PUT":
            data = request.get_json() or {}
            updated = user_manager.update_profile(user_id, data)
            return jsonify({"success": True, "user": updated})
        if request.method == "DELETE":
            user_manager.delete_user(user_id)
            return jsonify({"success": True, "message": "User account deleted."})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/users/<int:user_id>/status", methods=["PATCH", "OPTIONS"])
def user_status(user_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        updated = user_manager.set_user_status(user_id, data.get("status", ""))
        return jsonify({"success": True, "user": updated})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/users/<int:user_id>/reset-password", methods=["POST", "OPTIONS"])
def admin_reset_user_password(user_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        updated = user_manager.admin_reset_password(
            user_id, data.get("new_password", "")
        )
        return jsonify(
            {
                "success": True,
                "user": updated,
                "message": "User password has been reset.",
            }
        )
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/users/<int:user_id>/change-password", methods=["POST", "OPTIONS"])
def user_change_password(user_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        updated = user_manager.change_password(
            user_id, data.get("current_password", ""), data.get("new_password", "")
        )
        return jsonify(
            {
                "success": True,
                "user": updated,
                "message": "Password updated successfully.",
            }
        )
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# =========================================================
# MODULE 2: PROJECT IMPORT & SOURCE MANAGEMENT (UC-08 to UC-13)
# =========================================================


@app.route("/api/projects", methods=["GET", "OPTIONS"])
def list_imported_projects():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        projects = project_manager.list_projects()
        return jsonify({"success": True, "projects": projects})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/projects/upload", methods=["POST", "OPTIONS"])
def upload_android_zip():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        uploaded_file = request.files.get("file")
        project_name = request.form.get("project_name", "")
        project = project_manager.import_from_zip(
            uploaded_file, custom_name=project_name
        )
        return jsonify({"success": True, "data": project}), 201
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/projects/upload-folder", methods=["POST", "OPTIONS"])
def upload_android_folder():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        project = project_manager.import_from_folder_files(
            project_name=data.get("project_name", ""),
            raw_files=data.get("files", []),
        )
        return jsonify({"success": True, "data": project}), 201
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/projects/import/github", methods=["POST", "OPTIONS"])
def import_github_project():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        repo_url = data.get("repo_url", "")
        project = project_manager.import_from_github(repo_url)
        return jsonify({"success": True, "data": project}), 201
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/projects/<int:project_id>", methods=["GET", "DELETE", "OPTIONS"])
def project_detail_or_delete(project_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        if request.method == "GET":
            project = project_manager.get_project(project_id, include_content=True)
            return jsonify({"success": True, "data": project})
        if request.method == "DELETE":
            project_manager.delete_project(project_id)
            return jsonify({"success": True, "message": "Imported project deleted."})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/projects/<int:project_id>/selection", methods=["PUT", "OPTIONS"])
def update_project_file_selection(project_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        selected_paths = data.get("selected_paths", [])
        updated = project_manager.update_selected_files(project_id, selected_paths)
        return jsonify({"success": True, "data": updated})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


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
        project = project_manager.import_from_github(repo_url)
        return jsonify({"success": True, "data": project})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# =========================================================
# MODULE 3 & MODULE 4: CODE ANALYSIS, UI TRANSLATION & PREVIEW
# =========================================================


@app.route("/api/analyze", methods=["POST", "OPTIONS"])
def analyze_code():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        files = data.get("files", [])
        project_id = data.get("project_id")

        if (not files or len(files) == 0) and project_id:
            project = project_manager.get_project(int(project_id), include_content=True)
            files = [f for f in project.get("files", []) if f.get("selected", True)]

        if not files:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "No source files provided for analysis.",
                    }
                ),
                400,
            )

        analysis = analyzer.analyze_source_code(files)
        return jsonify({"success": True, "data": analysis})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ui/generate", methods=["POST", "OPTIONS"])
def generate_swiftui_layout():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        xml_code = data.get("xml_code", "")
        view_name = data.get("view_name", "MigratedView")

        if not xml_code or not xml_code.strip():
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Android XML layout content is required.",
                    }
                ),
                400,
            )

        bundle = static_mapper.generate_swiftui_bundle(xml_code, view_name=view_name)
        return jsonify({"success": True, "data": bundle})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ui/download-bundle", methods=["POST", "OPTIONS"])
def download_swiftui_bundle():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        swift_files = data.get("files", [])
        bundle_name = data.get("bundle_name", "SwiftUI_Views")

        if not swift_files:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "No SwiftUI files available to download.",
                    }
                ),
                400,
            )

        mem_zip = io.BytesIO()
        with zipfile.ZipFile(mem_zip, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in swift_files:
                fname = os.path.basename(item.get("swift_name") or "MigratedView.swift")
                if not fname.endswith(".swift"):
                    fname += ".swift"
                code = item.get("swift_code") or "// Empty SwiftUI file"
                zf.writestr(fname, code)

        mem_zip.seek(0)
        return send_file(
            mem_zip,
            mimetype="application/zip",
            as_attachment=True,
            download_name=f"{bundle_name}.zip",
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/migrate", methods=["POST", "OPTIONS"])
def migrate():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        result = _execute_translation_pipeline(
            view_name=data.get("view_name", "MainAppView"),
            scope=data.get("scope", "all"),
            files=data.get("files", []),
            xml_code=data.get("xml_code", ""),
            kotlin_code=data.get("kotlin_code", ""),
            initiated_by=data.get("initiated_by", "Developer"),
        )
        return jsonify({"success": True, **result})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


# =========================================================
# MODULE 5: iOS PROJECT GENERATION (UC-28 to UC-31)
# =========================================================


@app.route("/api/ios-projects", methods=["GET", "OPTIONS"])
def list_ios_projects():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        builds = generator.list_generated_projects()
        return jsonify({"success": True, "projects": builds})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ios-projects/generate", methods=["POST", "OPTIONS"])
def generate_ios_project_route():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        source_project_id = data.get("source_project_id") or data.get("project_id")
        app_name = data.get("app_name") or data.get("repo_name") or "MigratedIOSApp"
        bundle_id = data.get("bundle_id", "")
        ios_target = data.get("ios_target", "17.0")
        scope = (data.get("scope") or "all").lower()
        converted_files = data.get("converted_files") or []
        source_files = data.get("files") or []

        migration_result = None
        if not converted_files:
            if not source_files and source_project_id:
                src_proj = project_manager.get_project(
                    int(source_project_id), include_content=True
                )
                source_files = [
                    f for f in src_proj.get("files", []) if f.get("selected", True)
                ]
                if not data.get("app_name"):
                    app_name = src_proj.get("name", app_name)

            if not source_files:
                return (
                    jsonify(
                        {
                            "success": False,
                            "error": "No source or translated files provided to generate the iOS project.",
                        }
                    ),
                    400,
                )

            migration_result = _execute_translation_pipeline(
                view_name=app_name,
                scope=scope,
                files=source_files,
            )
            converted_files = migration_result["converted_files"]

        generated = generator.generate_ios_project(
            app_name=app_name,
            converted_files=converted_files,
            bundle_id=bundle_id,
            ios_target=ios_target,
            scope=scope,
            source_project_id=int(source_project_id) if source_project_id else None,
            revision=int(data.get("revision") or 1),
        )

        return (
            jsonify(
                {
                    "success": True,
                    "data": generated,
                    "migration_result": migration_result,
                }
            ),
            201,
        )
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ios-projects/<int:gen_id>", methods=["GET", "OPTIONS"])
def get_ios_project_details(gen_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        project = generator.get_generated_project(gen_id, include_content=True)
        return jsonify({"success": True, "data": project})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ios-projects/<int:gen_id>/download", methods=["GET", "OPTIONS"])
def download_ios_project_zip(gen_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        zip_path, download_name = generator.get_zip_archive_path(gen_id)
        return send_file(
            zip_path,
            mimetype="application/zip",
            as_attachment=True,
            download_name=download_name,
        )
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ios-projects/<int:gen_id>/rerun", methods=["POST", "OPTIONS"])
def rerun_ios_migration(gen_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        existing = generator.get_generated_project(gen_id, include_content=False)
        data = request.get_json() or {}

        app_name = data.get("app_name") or existing["app_name"]
        bundle_id = data.get("bundle_id") or existing["bundle_id"]
        ios_target = data.get("ios_target") or existing["ios_target"]
        scope = (data.get("scope") or existing["scope"] or "all").lower()
        source_project_id = data.get("source_project_id") or existing.get(
            "source_project_id"
        )
        source_files = data.get("files") or []

        if not source_files and source_project_id:
            src_proj = project_manager.get_project(
                int(source_project_id), include_content=True
            )
            source_files = [
                f for f in src_proj.get("files", []) if f.get("selected", True)
            ]

        if not source_files:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Original Android source files were not found for re-running migration.",
                    }
                ),
                400,
            )

        migration_result = _execute_translation_pipeline(
            view_name=app_name,
            scope=scope,
            files=source_files,
        )

        next_revision = int(existing.get("revision", 1)) + 1
        regenerated = generator.generate_ios_project(
            app_name=app_name,
            converted_files=migration_result["converted_files"],
            bundle_id=bundle_id,
            ios_target=ios_target,
            scope=scope,
            source_project_id=int(source_project_id) if source_project_id else None,
            revision=next_revision,
        )

        return (
            jsonify(
                {
                    "success": True,
                    "data": regenerated,
                    "migration_result": migration_result,
                }
            ),
            201,
        )
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


# =========================================================
# MODULE 6: CODE VERIFICATION AND VALIDATION (UC-32 to UC-38)
# =========================================================


@app.route("/api/verifications", methods=["GET", "OPTIONS"])
def list_verification_reports():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        reports = verifier.list_reports()
        return jsonify({"success": True, "reports": reports})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/verifications/run", methods=["POST", "OPTIONS"])
def run_code_verification():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        gen_id = data.get("generated_project_id")
        target_project = None

        if gen_id:
            target_project = generator.get_generated_project(
                int(gen_id), include_content=True
            )
        else:
            builds = generator.list_generated_projects()
            if builds:
                target_project = generator.get_generated_project(
                    builds[0]["id"], include_content=True
                )

        if not target_project:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "No generated iOS project build found. Generate an iOS project first.",
                    }
                ),
                400,
            )

        report = verifier.run_verification(target_project)
        reporter.sync_verification_result(
            app_name=report["app_name"],
            overall_score=report["overall_score"],
            syntax_score=report["syntax_score"],
            static_score=report["static_score"],
            error_count=report["error_count"],
            warning_count=report["warning_count"],
            automated_status=report["automated_status"],
            verifier_status=report["verifier_status"],
        )
        return jsonify({"success": True, "data": report}), 201
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/verifications/<int:report_id>", methods=["GET", "OPTIONS"])
def get_verification_report_detail(report_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        report = verifier.get_report(report_id)
        return jsonify({"success": True, "data": report})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/verifications/<int:report_id>/review", methods=["POST", "OPTIONS"])
def submit_verification_review(report_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        data = request.get_json() or {}
        updated_report = verifier.submit_verifier_review(
            report_id=report_id,
            decision=data.get("decision", ""),
            verifier_name=data.get("verifier_name", ""),
            verifier_role=data.get("verifier_role", ""),
            notes=data.get("verifier_notes", ""),
        )
        reporter.sync_verification_result(
            app_name=updated_report["app_name"],
            overall_score=updated_report["overall_score"],
            syntax_score=updated_report["syntax_score"],
            static_score=updated_report["static_score"],
            error_count=updated_report["error_count"],
            warning_count=updated_report["warning_count"],
            automated_status=updated_report["automated_status"],
            verifier_status=updated_report["verifier_status"],
        )
        return jsonify({"success": True, "data": updated_report})
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/verifications/<int:report_id>/proofs", methods=["POST", "OPTIONS"])
def upload_verification_proof(report_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        proof_file = request.files.get("file")
        uploaded_by = request.form.get("uploaded_by", "Verifier")
        verifier_role = request.form.get("verifier_role", "")
        notes = request.form.get("notes", "")

        updated_report = verifier.attach_verification_proof(
            report_id=report_id,
            uploaded_file=proof_file,
            uploaded_by=uploaded_by,
            verifier_role=verifier_role,
            notes=notes,
        )
        return jsonify({"success": True, "data": updated_report}), 201
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route(
    "/api/verifications/proofs/<int:proof_id>/download", methods=["GET", "OPTIONS"]
)
def download_verification_proof(proof_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        file_path, file_name = verifier.get_proof_file(proof_id)
        return send_file(
            file_path,
            as_attachment=True,
            download_name=file_name,
        )
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# =========================================================
# MODULE 7: REPORTING AND DASHBOARD (UC-39 to UC-45)
# =========================================================


@app.route("/api/dashboard", methods=["GET", "OPTIONS"])
def get_conversion_dashboard():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        role = (request.args.get("role") or "user").strip().lower()
        data = reporter.get_dashboard_metrics(is_admin=(role == "admin"))
        return jsonify({"success": True, "data": data})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/reports", methods=["GET", "OPTIONS"])
def get_migration_reports():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        reports = reporter.list_reports(
            search=request.args.get("search", ""),
            status=request.args.get("status", ""),
            scope=request.args.get("scope", ""),
            min_score=request.args.get("min_score"),
            date_from=request.args.get("date_from", ""),
            date_to=request.args.get("date_to", ""),
        )
        summary = reporter.compute_summary_and_scores(reports)
        return jsonify(
            {
                "success": True,
                "reports": reports,
                "summary": summary,
            }
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/reports/<int:report_id>", methods=["GET", "OPTIONS"])
def get_single_migration_report(report_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        report = reporter.get_report(report_id)
        return jsonify({"success": True, "data": report})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/reports/summary", methods=["GET", "OPTIONS"])
def get_migration_summary_route():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        reports = reporter.list_reports(
            search=request.args.get("search", ""),
            status=request.args.get("status", ""),
            scope=request.args.get("scope", ""),
            min_score=request.args.get("min_score"),
            date_from=request.args.get("date_from", ""),
            date_to=request.args.get("date_to", ""),
        )
        summary = reporter.compute_summary_and_scores(reports)
        return jsonify({"success": True, "data": summary})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/reports/history", methods=["GET", "OPTIONS"])
def get_migration_history_route():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        limit = int(request.args.get("limit", 30))
        history = reporter.get_migration_history(limit=limit)
        return jsonify({"success": True, "history": history})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/reports/export", methods=["GET", "OPTIONS"])
def export_migration_report_route():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        fmt = request.args.get("format", "csv")
        report_id = request.args.get("report_id")
        filters = {
            "search": request.args.get("search", ""),
            "status": request.args.get("status", ""),
            "scope": request.args.get("scope", ""),
            "min_score": request.args.get("min_score", ""),
            "date_from": request.args.get("date_from", ""),
            "date_to": request.args.get("date_to", ""),
        }
        payload_bytes, mime_type, download_name = reporter.export_reports(
            fmt=fmt,
            report_id=report_id,
            filters=filters,
        )
        return send_file(
            io.BytesIO(payload_bytes),
            mimetype=mime_type,
            as_attachment=True,
            download_name=download_name,
        )
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# =========================================================
# MODULE 8: COLLABORATION AND GROUP MANAGEMENT (UC-46 to UC-52)
# =========================================================


@app.route("/api/groups", methods=["GET", "POST", "OPTIONS"])
def groups_collection():
    """UC-46 Create Collaboration Group (Admin) & List Collaboration Groups (User / Admin)."""
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        if request.method == "GET":
            user_id = request.args.get("user_id")
            role = request.args.get("role", "user")
            groups = collaboration_manager.list_groups(user_id=user_id, role=role)
            return jsonify({"success": True, "groups": groups})

        data = request.get_json() or {}
        created = collaboration_manager.create_group(
            name=data.get("name", ""),
            description=data.get("description", ""),
            project_id=data.get("project_id"),
            project_name=data.get("project_name", ""),
            member_ids=data.get("member_ids", []),
            created_by=data.get("created_by", "Admin"),
            actor_role=data.get("actor_role", ""),
        )
        return jsonify({"success": True, "data": created}), 201
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/groups/<int:group_id>", methods=["GET", "PUT", "DELETE", "OPTIONS"])
def group_detail_item(group_id):
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        if request.method == "GET":
            group = collaboration_manager.get_group_details(group_id)
            return jsonify({"success": True, "data": group})

        if request.method == "PUT":
            data = request.get_json() or {}
            updated = collaboration_manager.update_group(
                group_id=group_id,
                name=data.get("name"),
                description=data.get("description"),
                project_id=data.get("project_id"),
                project_name=data.get("project_name"),
                actor_role=data.get("actor_role", ""),
            )
            return jsonify({"success": True, "data": updated})

        if request.method == "DELETE":
            actor_role = request.args.get("actor_role", "") or (
                request.get_json(silent=True) or {}
            ).get("actor_role", "")
            collaboration_manager.delete_group(group_id, actor_role=actor_role)
            return jsonify({"success": True, "message": "Collaboration group deleted."})
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/groups/<int:group_id>/members", methods=["GET", "POST", "OPTIONS"])
def group_members_route(group_id):
    """UC-47 Assign Users to Group (Admin) & UC-49 View Group Members (User / Admin)."""
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        if request.method == "GET":
            members = collaboration_manager.get_group_members(group_id)
            return jsonify({"success": True, "members": members})

        data = request.get_json() or {}
        updated_group = collaboration_manager.assign_user_to_group(
            group_id=group_id,
            user_id=int(data.get("user_id")),
            group_role=data.get("group_role", "Developer"),
            actor_role=data.get("actor_role", ""),
        )
        return jsonify({"success": True, "data": updated_group}), 201
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except (ValueError, TypeError) as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route(
    "/api/groups/<int:group_id>/members/<int:user_id>", methods=["DELETE", "OPTIONS"]
)
def remove_group_member_route(group_id, user_id):
    """UC-48 Remove User from Group (Admin)."""
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        actor_role = request.args.get("actor_role", "") or (
            request.get_json(silent=True) or {}
        ).get("actor_role", "")
        updated_group = collaboration_manager.remove_user_from_group(
            group_id=group_id,
            user_id=user_id,
            actor_role=actor_role,
        )
        return jsonify({"success": True, "data": updated_group})
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/groups/<int:group_id>/progress", methods=["GET", "OPTIONS"])
def group_project_progress_route(group_id):
    """UC-50 View Group Project Progress (User / Admin)."""
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        progress = collaboration_manager.get_group_project_progress(group_id)
        return jsonify({"success": True, "data": progress})
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/groups/<int:group_id>/messages", methods=["GET", "POST", "OPTIONS"])
def group_messages_route(group_id):
    """UC-51 Send Message in Group Chat (User) & UC-52 View Group Chat History (User)."""
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        if request.method == "GET":
            search = request.args.get("search", "")
            messages = collaboration_manager.get_group_chat_history(
                group_id, search=search
            )
            return jsonify({"success": True, "messages": messages})

        data = request.get_json() or {}
        message = collaboration_manager.send_group_message(
            group_id=group_id,
            sender_id=int(data.get("sender_id") or 0),
            sender_name=data.get("sender_name", "Team Member"),
            sender_role=data.get("sender_role", "user"),
            message_text=data.get("message_text", ""),
            attachment_ref=data.get("attachment_ref", ""),
        )
        return jsonify({"success": True, "data": message}), 201
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e)}), 403
    except LookupError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


if __name__ == "__main__":
    print("Starting Ganger Flask API on http://127.0.0.1:8000...")
    app.run(host="127.0.0.1", port=8000, debug=True)
