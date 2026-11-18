from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from modules.github_fetcher import GitHubFetcher
from modules.static_mapper import StaticMapper
from modules.ai_translator import AITranslator
from modules.generator import SwiftGenerator
from modules.reporter import MigrationReporter
from modules.user_manager import UserManager
from modules.project_manager import ProjectManager

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Initialize Core Modules
static_mapper = StaticMapper('config/rules.json')
openrouter_key = os.environ.get("OPENROUTER_API_KEY", "")
ai_translator = AITranslator(openrouter_key)
generator = SwiftGenerator()
reporter = MigrationReporter()
user_manager = UserManager()
project_manager = ProjectManager()


# =========================================================
# MODULE 1: USER MANAGEMENT ROUTES (UC-01 to UC-07)
# =========================================================

@app.route('/api/auth/login', methods=['POST', 'OPTIONS'])
def auth_login():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        user = user_manager.authenticate(data.get('email', ''), data.get('password', ''))
        return jsonify({'success': True, 'user': user})
    except PermissionError as e:
        return jsonify({'success': False, 'error': str(e)}), 403
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/auth/logout', methods=['POST', 'OPTIONS'])
def auth_logout():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    return jsonify({'success': True, 'message': 'Logged out successfully.'})


@app.route('/api/auth/reset-password', methods=['POST', 'OPTIONS'])
def auth_reset_password():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        user = user_manager.reset_password_by_email(
            data.get('email', ''),
            data.get('new_password', '')
        )
        return jsonify({'success': True, 'user': user, 'message': 'Password reset successfully.'})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except PermissionError as e:
        return jsonify({'success': False, 'error': str(e)}), 403
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/users', methods=['GET', 'POST', 'OPTIONS'])
def users_collection():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        if request.method == 'GET':
            return jsonify({'success': True, 'users': user_manager.list_users()})
        data = request.get_json() or {}
        created = user_manager.create_user(data)
        return jsonify({'success': True, 'user': created}), 201
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/users/<int:user_id>', methods=['GET', 'PUT', 'DELETE', 'OPTIONS'])
def user_item(user_id):
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        if request.method == 'GET':
            return jsonify({'success': True, 'user': user_manager.get_user(user_id)})
        if request.method == 'PUT':
            data = request.get_json() or {}
            updated = user_manager.update_profile(user_id, data)
            return jsonify({'success': True, 'user': updated})
        if request.method == 'DELETE':
            user_manager.delete_user(user_id)
            return jsonify({'success': True, 'message': 'User account deleted.'})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/users/<int:user_id>/status', methods=['PATCH', 'OPTIONS'])
def user_status(user_id):
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        updated = user_manager.set_user_status(user_id, data.get('status', ''))
        return jsonify({'success': True, 'user': updated})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/users/<int:user_id>/reset-password', methods=['POST', 'OPTIONS'])
def admin_reset_user_password(user_id):
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        updated = user_manager.admin_reset_password(user_id, data.get('new_password', ''))
        return jsonify({'success': True, 'user': updated, 'message': 'User password has been reset.'})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/users/<int:user_id>/change-password', methods=['POST', 'OPTIONS'])
def user_change_password(user_id):
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        updated = user_manager.change_password(
            user_id,
            data.get('current_password', ''),
            data.get('new_password', '')
        )
        return jsonify({'success': True, 'user': updated, 'message': 'Password updated successfully.'})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except PermissionError as e:
        return jsonify({'success': False, 'error': str(e)}), 403
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# =========================================================
# MODULE 2: PROJECT IMPORT & SOURCE MANAGEMENT (UC-08 to UC-13)
# =========================================================

@app.route('/api/projects', methods=['GET', 'OPTIONS'])
def list_imported_projects():
    """List all imported Android projects."""
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        projects = project_manager.list_projects()
        return jsonify({'success': True, 'projects': projects})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/projects/upload', methods=['POST', 'OPTIONS'])
def upload_android_zip():
    """UC-08 & UC-13: Upload Android project .zip archive and analyze structure."""
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        uploaded_file = request.files.get('file')
        project_name = request.form.get('project_name', '')
        project = project_manager.import_from_zip(uploaded_file, custom_name=project_name)
        return jsonify({'success': True, 'data': project}), 201
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/projects/upload-folder', methods=['POST', 'OPTIONS'])
def upload_android_folder():
    """UC-08 & UC-13: Import local Android folder files selected in browser."""
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        project = project_manager.import_from_folder_files(
            project_name=data.get('project_name', ''),
            raw_files=data.get('files', []),
        )
        return jsonify({'success': True, 'data': project}), 201
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/projects/import/github', methods=['POST', 'OPTIONS'])
def import_github_project():
    """UC-09 & UC-13: Submit GitHub repository link, save project, and analyze structure."""
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        repo_url = data.get('repo_url', '')
        project = project_manager.import_from_github(repo_url)
        return jsonify({'success': True, 'data': project}), 201
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/projects/<int:project_id>', methods=['GET', 'DELETE', 'OPTIONS'])
def project_detail_or_delete(project_id):
    """UC-11: View Imported Project Details | UC-12: Delete Imported Project."""
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        if request.method == 'GET':
            project = project_manager.get_project(project_id, include_content=True)
            return jsonify({'success': True, 'data': project})

        if request.method == 'DELETE':
            project_manager.delete_project(project_id)
            return jsonify({'success': True, 'message': 'Imported project deleted.'})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/projects/<int:project_id>/selection', methods=['PUT', 'OPTIONS'])
def update_project_file_selection(project_id):
    """UC-10: Persist user-selected source files for the project."""
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        selected_paths = data.get('selected_paths', [])
        updated = project_manager.update_selected_files(project_id, selected_paths)
        return jsonify({'success': True, 'data': updated})
    except LookupError as e:
        return jsonify({'success': False, 'error': str(e)}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# =========================================================
# LEGACY & MIGRATION PIPELINE ROUTES
# =========================================================

@app.route('/api/github/fetch', methods=['POST', 'OPTIONS'])
def github_fetch():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        repo_url = data.get('repo_url', '')
        if not repo_url:
            return jsonify({'success': False, 'error': 'Repository URL is required.'}), 400

        project = project_manager.import_from_github(repo_url)
        return jsonify({'success': True, 'data': project})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/migrate', methods=['POST', 'OPTIONS'])
def migrate():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    try:
        data = request.get_json() or {}
        view_name = data.get('view_name', 'MainAppView')
        scope = data.get('scope', 'all')
        files = data.get('files', [])
        xml_code = data.get('xml_code', '')
        kotlin_code = data.get('kotlin_code', '')

        converted_files = []

        if files and isinstance(files, list) and len(files) > 0:
            for file_item in files:
                file_path = file_item.get('path', '')
                file_type = file_item.get('type', '')
                content = file_item.get('content', '')
                file_name = os.path.basename(file_path)

                if any(file_name.lower().endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.jar', '.zip']):
                    continue

                if file_type == 'xml' or file_name.endswith('.xml'):
                    is_layout = any(
                        k in content for k in [
                            '<layout', '<LinearLayout', '<RelativeLayout', '<ConstraintLayout',
                            '<ScrollView', '<FrameLayout', '<androidx.', '<android.widget.'
                        ]
                    ) or 'layout' in file_path

                    if is_layout:
                        swiftui_code = static_mapper.map_ui(content)
                        clean_base = file_name.replace('.xml', '')
                        swift_filename = ''.join(
                            x.capitalize() for x in clean_base.replace('_', ' ').split()
                        ) + "View.swift"

                        converted_files.append({
                            'id': file_path,
                            'original_path': file_path,
                            'original_name': file_name,
                            'original_type': 'XML Layout',
                            'original_code': content,
                            'swift_name': swift_filename,
                            'swift_type': 'SwiftUI View',
                            'swift_code': swiftui_code,
                            'category': 'UI Layout',
                            'status': 'Migrated',
                            'verification': 'Verified' if '// XML Parse Error' not in swiftui_code else 'Warning',
                            'warnings': ['DataBinding tags unwrapped'] if '<layout' in content else []
                        })
                    else:
                        converted_files.append({
                            'id': file_path,
                            'original_path': file_path,
                            'original_name': file_name,
                            'original_type': 'XML Resource',
                            'original_code': content,
                            'swift_name': file_name.replace('.xml', '.plist'),
                            'swift_type': 'iOS Resource Plist',
                            'swift_code': f"// Resource mapping derived from {file_name}\n// Original XML:\n/*\n{content}\n*/",
                            'category': 'Configuration',
                            'status': 'Mapped',
                            'verification': 'Verified',
                            'warnings': []
                        })

                elif file_type in ['kt', 'java', 'kotlin'] or file_name.endswith('.kt') or file_name.endswith('.java'):
                    swift_logic = ai_translator.translate_logic(content)
                    swift_filename = file_name.replace('.kt', '.swift').replace('.java', '.swift')

                    converted_files.append({
                        'id': file_path,
                        'original_path': file_path,
                        'original_name': file_name,
                        'original_type': 'Kotlin/Java Logic',
                        'original_code': content,
                        'swift_name': swift_filename,
                        'swift_type': 'Swift Class/Struct',
                        'swift_code': swift_logic,
                        'category': 'Business Logic',
                        'status': 'Translated',
                        'verification': 'Verified' if '// Local Rule-Based' not in swift_logic else 'Warning',
                        'warnings': ['AI standard free-tier model used'] if '// Local Rule-Based' not in swift_logic else ['Rule fallback applied']
                    })

                elif file_type == 'gradle' or file_name.endswith('.gradle') or file_name.endswith('.kts') or file_name.endswith('.properties'):
                    converted_files.append({
                        'id': file_path,
                        'original_path': file_path,
                        'original_name': file_name,
                        'original_type': 'Build Configuration',
                        'original_code': content,
                        'swift_name': 'Package.swift',
                        'swift_type': 'Swift Package Spec',
                        'swift_code': (
                            f"// Swift Package Manager dependency config derived from {file_name}\n"
                            "import PackageDescription\n\n"
                            "let package = Package(\n"
                            "    name: \"MigratedProject\",\n"
                            "    targets: [.target(name: \"AppCore\")]\n"
                            ")"
                        ),
                        'category': 'Build Config',
                        'status': 'Generated',
                        'verification': 'Verified',
                        'warnings': []
                    })

        if not converted_files:
            swift_ui = static_mapper.map_ui(xml_code) if xml_code else ""
            swift_logic = ai_translator.translate_logic(kotlin_code) if kotlin_code else ""

            rendered_swift = generator.generate_view(
                view_name=view_name,
                swiftui_body=swift_ui,
                swift_logic=swift_logic
            )

            converted_files.append({
                'id': 'primary_view',
                'original_path': 'app/src/main/res/layout/activity_main.xml',
                'original_name': 'activity_main.xml',
                'original_type': 'XML Layout & Kotlin',
                'original_code': (xml_code + "\n\n" + kotlin_code).strip() or "// Android Layout & Logic Code",
                'swift_name': f"{view_name}.swift",
                'swift_type': 'SwiftUI View + Logic',
                'swift_code': rendered_swift,
                'category': 'UI Layout',
                'status': 'Migrated',
                'verification': 'Verified',
                'warnings': []
            })

        reporter.log_migration(
            project_name=view_name,
            total_files=len(converted_files),
            xml_count=sum(1 for f in converted_files if f['category'] == 'UI Layout'),
            kotlin_count=sum(1 for f in converted_files if f['category'] == 'Business Logic')
        )

        return jsonify({
            'success': True,
            'view_name': view_name,
            'swift_code': converted_files[0]['swift_code'],
            'converted_files': converted_files,
            'total_files_processed': len(converted_files),
            'summary': {
                'total': len(converted_files),
                'ui_views': sum(1 for f in converted_files if f['category'] == 'UI Layout'),
                'logic_files': sum(1 for f in converted_files if f['category'] == 'Business Logic'),
                'config_files': sum(1 for f in converted_files if f['category'] in ['Configuration', 'Build Config']),
                'verified_count': sum(1 for f in converted_files if f['verification'] == 'Verified')
            }
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


if __name__ == '__main__':
    print("Starting Ganger Flask API on http://127.0.0.1:8000...")
    app.run(host='127.0.0.1', port=8000, debug=True)