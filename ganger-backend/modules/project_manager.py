# ganger-backend/modules/project_manager.py
import json
import os
import re
import sqlite3
import zipfile
from datetime import datetime
from werkzeug.utils import secure_filename
from modules.analyzer import Analyzer
from modules.github_fetcher import GitHubFetcher


class ProjectManager:
    """
    Handles Module 2 (Project Import and Source Management):
    UC-08 Upload Android Project (.zip / folder files)
    UC-09 Submit GitHub Repository Link
    UC-10 Browse and Select Files
    UC-11 View Imported Project Details
    UC-12 Delete Imported Project
    UC-13 Analyze Android Project Structure
    """

    ALLOWED_EXTS = {
        ".xml",
        ".kt",
        ".java",
        ".gradle",
        ".properties",
        ".kts",
    }

    SKIP_DIRS = {
        "build",
        ".gradle",
        ".git",
        ".idea",
        "node_modules",
        "__macosx",
        "test",
        "androidtest",
        "gradle",
    }

    def __init__(self, db_path=None, upload_dir=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.db_path = db_path or os.path.join(base_dir, "ganger.db")
        self.upload_dir = upload_dir or os.path.join(base_dir, "uploads")
        os.makedirs(self.upload_dir, exist_ok=True)
        self.analyzer = Analyzer()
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
                CREATE TABLE IF NOT EXISTS projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    source_ref TEXT NOT NULL,
                    branch TEXT DEFAULT 'main',
                    status TEXT NOT NULL DEFAULT 'Imported',
                    total_files INTEGER NOT NULL DEFAULT 0,
                    total_loc INTEGER NOT NULL DEFAULT 0,
                    structure_json TEXT NOT NULL DEFAULT '{}',
                    archive_path TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS project_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    filename TEXT NOT NULL,
                    path TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    category TEXT NOT NULL,
                    loc INTEGER NOT NULL DEFAULT 0,
                    selected INTEGER NOT NULL DEFAULT 1,
                    content TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                )
                """
            )
            conn.commit()

    def _should_skip_path(self, rel_path: str) -> bool:
        parts = [p.lower() for p in rel_path.replace("\\", "/").split("/") if p]
        if any(part in self.SKIP_DIRS for part in parts[:-1]):
            return True
        if parts and parts[-1].startswith("."):
            return True
        ext = os.path.splitext(rel_path.lower())[1]
        return ext not in self.ALLOWED_EXTS

    def _strip_common_root(self, file_entries: list) -> list:
        """If all files inside a ZIP share one top-level folder (e.g. MyApp-main/...), strip that prefix."""
        if not file_entries:
            return file_entries
        split_paths = [e["path"].replace("\\", "/").split("/") for e in file_entries]
        if all(len(p) > 1 for p in split_paths):
            first_segments = {p[0] for p in split_paths}
            if len(first_segments) == 1:
                for entry in file_entries:
                    trimmed = "/".join(entry["path"].replace("\\", "/").split("/")[1:])
                    entry["path"] = trimmed
                    entry["filename"] = trimmed
        return file_entries

    def _normalize_file_record(self, path: str, content: str) -> dict:
        clean_path = path.replace("\\", "/").lstrip("/")
        ext = os.path.splitext(clean_path.lower())[1].lstrip(".") or "file"
        category = self.analyzer.classify_file(clean_path, content)
        loc = content.count("\n") + 1 if content else 0
        return {
            "filename": clean_path,
            "path": clean_path,
            "type": ext,
            "category": category,
            "loc": loc,
            "selected": True,
            "content": content,
        }

    def _save_project_record(
        self,
        name: str,
        source_type: str,
        source_ref: str,
        branch: str,
        files: list,
        archive_path: str = "",
    ) -> dict:
        if not files:
            raise ValueError(
                "No valid Android source files (.kt, .java, .xml, .gradle) were found in the project."
            )

        structure = self.analyzer.analyze_structure(files)
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

        with self._get_conn() as conn:
            cursor = conn.execute(
                """
                INSERT INTO projects (
                    name, source_type, source_ref, branch, status,
                    total_files, total_loc, structure_json, archive_path, created_at
                )
                VALUES (?, ?, ?, ?, 'Imported', ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    source_type,
                    source_ref,
                    branch or "main",
                    len(files),
                    structure["total_loc"],
                    json.dumps(structure),
                    archive_path,
                    now,
                ),
            )
            project_id = cursor.lastrowid

            conn.executemany(
                """
                INSERT INTO project_files (
                    project_id, filename, path, file_type, category, loc, selected, content
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        project_id,
                        f["filename"],
                        f["path"],
                        f["type"],
                        f["category"],
                        f["loc"],
                        1 if f.get("selected", True) else 0,
                        f["content"],
                    )
                    for f in files
                ],
            )
            conn.commit()

        return self.get_project(project_id, include_content=True)

    # UC-08: Upload Android Project (.zip archive)
    def import_from_zip(self, file_storage, custom_name: str = "") -> dict:
        if not file_storage or not file_storage.filename:
            raise ValueError("Please select an Android project .zip archive to upload.")

        original_name = secure_filename(file_storage.filename)
        if not original_name.lower().endswith(".zip"):
            raise ValueError("Only .zip archives are supported for archive upload.")

        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        saved_filename = f"{timestamp}_{original_name}"
        saved_path = os.path.join(self.upload_dir, saved_filename)
        file_storage.save(saved_path)

        extracted_files = []
        try:
            if not zipfile.is_zipfile(saved_path):
                os.remove(saved_path)
                raise ValueError("Uploaded file is not a valid ZIP archive.")

            with zipfile.ZipFile(saved_path, "r") as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    rel_path = info.filename.replace("\\", "/")
                    # Guard against path traversal
                    if ".." in rel_path.split("/") or rel_path.startswith("/"):
                        continue
                    if self._should_skip_path(rel_path):
                        continue
                    if info.file_size > 500_000:
                        continue

                    raw_bytes = zf.read(info.filename)
                    content = raw_bytes.decode("utf-8", errors="replace")
                    extracted_files.append(self._normalize_file_record(rel_path, content))
        except Exception:
            if os.path.exists(saved_path):
                os.remove(saved_path)
            raise

        extracted_files = self._strip_common_root(extracted_files)
        project_name = (
            custom_name.strip()
            or re.sub(r"\.zip$", "", file_storage.filename, flags=re.IGNORECASE).strip()
            or "UploadedAndroidProject"
        )

        return self._save_project_record(
            name=project_name,
            source_type="zip",
            source_ref=file_storage.filename,
            branch="local",
            files=extracted_files,
            archive_path=saved_path,
        )

    # UC-08 (Alternative): Upload local directory files directly from browser folder picker
    def import_from_folder_files(self, project_name: str, raw_files: list) -> dict:
        if not raw_files or not isinstance(raw_files, list):
            raise ValueError("No files were provided from the selected folder.")

        normalized = []
        for item in raw_files:
            rel_path = (item.get("path") or item.get("filename") or "").replace("\\", "/")
            if not rel_path or self._should_skip_path(rel_path):
                continue
            content = item.get("content") or ""
            normalized.append(self._normalize_file_record(rel_path, content))

        normalized = self._strip_common_root(normalized)
        clean_name = (project_name or "LocalAndroidProject").strip()

        return self._save_project_record(
            name=clean_name,
            source_type="folder",
            source_ref=f"{clean_name}/",
            branch="local",
            files=normalized,
        )

    # UC-09: Submit GitHub Repository Link
    def import_from_github(self, repo_url: str, token: str = None) -> dict:
        if not repo_url or not repo_url.strip():
            raise ValueError("GitHub repository URL is required.")

        fetcher = GitHubFetcher(token=token)
        fetched = fetcher.fetch_repo(repo_url.strip())

        normalized = []
        for f in fetched.get("files", []):
            rel_path = f.get("path") or f.get("filename") or ""
            if not rel_path or self._should_skip_path(rel_path):
                continue
            normalized.append(self._normalize_file_record(rel_path, f.get("content") or ""))

        repo_full = fetched.get("repo") or repo_url.strip()
        short_name = repo_full.split("/")[-1] if "/" in repo_full else repo_full

        return self._save_project_record(
            name=short_name,
            source_type="github",
            source_ref=repo_url.strip(),
            branch=fetched.get("branch") or "main",
            files=normalized,
        )

    # List all imported projects (summary view)
    def list_projects(self) -> list:
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()

        results = []
        for row in rows:
            structure = json.loads(row["structure_json"] or "{}")
            tags = []
            if structure.get("logic_file_count", 0) > 0:
                tags.append("kt")
            if structure.get("ui_layout_count", 0) > 0 or structure.get("xml_resource_count", 0) > 0:
                tags.append("xml")
            if structure.get("build_file_count", 0) > 0:
                tags.append("gradle")

            results.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "repo": row["name"],
                    "source_type": row["source_type"],
                    "source_ref": row["source_ref"],
                    "branch": row["branch"],
                    "status": row["status"],
                    "total_files": row["total_files"],
                    "total_loc": row["total_loc"],
                    "structure": structure,
                    "tags": tags,
                    "created_at": row["created_at"],
                }
            )
        return results

    # UC-11: View Imported Project Details
    def get_project(self, project_id: int, include_content: bool = True) -> dict:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not row:
                raise LookupError("Imported project not found.")

            file_rows = conn.execute(
                "SELECT * FROM project_files WHERE project_id = ? ORDER BY path ASC",
                (project_id,),
            ).fetchall()

        structure = json.loads(row["structure_json"] or "{}")
        files = []
        for fr in file_rows:
            entry = {
                "id": fr["id"],
                "filename": fr["filename"],
                "path": fr["path"],
                "type": fr["file_type"],
                "category": fr["category"],
                "loc": fr["loc"],
                "selected": bool(fr["selected"]),
            }
            if include_content:
                entry["content"] = fr["content"]
            files.append(entry)

        return {
            "id": row["id"],
            "name": row["name"],
            "repo": row["name"],
            "source_type": row["source_type"],
            "source_ref": row["source_ref"],
            "branch": row["branch"],
            "status": row["status"],
            "total_files": row["total_files"],
            "total_loc": row["total_loc"],
            "structure": structure,
            "created_at": row["created_at"],
            "files": files,
        }

    # UC-10: Persist user file selection changes
    def update_selected_files(self, project_id: int, selected_paths: list) -> dict:
        selected_set = set(selected_paths or [])
        with self._get_conn() as conn:
            row = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not row:
                raise LookupError("Imported project not found.")

            file_rows = conn.execute(
                "SELECT id, path FROM project_files WHERE project_id = ?",
                (project_id,),
            ).fetchall()

            for fr in file_rows:
                flag = 1 if fr["path"] in selected_set else 0
                conn.execute("UPDATE project_files SET selected = ? WHERE id = ?", (flag, fr["id"]))
            conn.commit()

        return self.get_project(project_id, include_content=True)

    # UC-12: Delete Imported Project
    def delete_project(self, project_id: int) -> bool:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not row:
                raise LookupError("Imported project not found.")

            archive_path = row["archive_path"]
            conn.execute("DELETE FROM project_files WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            conn.commit()

        if archive_path and os.path.exists(archive_path):
            try:
                os.remove(archive_path)
            except OSError:
                pass

        return True