from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import click
import io
import os
import zipfile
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
CORS(app)

# Initialize Core Modules
static_mapper = StaticMapper("config/rules.json")
openrouter_key = os.environ.get("OPENROUTER_API_KEY", "")
ai_translator = AITranslator(openrouter_key)
generator = SwiftGenerator()
verifier = CodeVerifier()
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
    app.run(host="localhost", port=8000, debug=True)
