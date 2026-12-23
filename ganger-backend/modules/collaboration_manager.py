# ganger-backend/modules/collaboration_manager.py
import os
import sqlite3
from datetime import datetime


class CollaborationManager:
    """
    Handles Module 8: Collaboration and Group Management
    - UC-46 Create Collaboration Group (Admin)
    - UC-47 Assign Users to Group (Admin)
    - UC-48 Remove User from Group (Admin)
    - UC-49 View Group Members (User / Admin)
    - UC-50 View Group Project Progress (User / Admin)
    - UC-51 Send Message in Group Chat (User)
    - UC-52 View Group Chat History (User)
    """

    def __init__(self, db_path=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.db_path = db_path or os.path.join(base_dir, "ganger.db")
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS collaboration_groups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    description TEXT NOT NULL DEFAULT '',
                    project_id INTEGER,
                    project_name TEXT NOT NULL DEFAULT '',
                    created_by TEXT NOT NULL DEFAULT 'Admin',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS group_members (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    group_role TEXT NOT NULL DEFAULT 'Developer',
                    added_at TEXT NOT NULL,
                    UNIQUE(group_id, user_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS group_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id INTEGER NOT NULL,
                    sender_id INTEGER NOT NULL,
                    sender_name TEXT NOT NULL,
                    sender_role TEXT NOT NULL DEFAULT 'user',
                    message_text TEXT NOT NULL,
                    attachment_ref TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()
            self._seed_default_workspace(conn)

    def _seed_default_workspace(self, conn):
        count = conn.execute("SELECT COUNT(*) FROM collaboration_groups").fetchone()[0]
        if count > 0:
            return

        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        project_id = None
        project_name = "GangerAndroidClient"
        try:
            proj = conn.execute(
                "SELECT id, name FROM projects ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if proj:
                project_id = proj["id"]
                project_name = proj["name"]
        except sqlite3.OperationalError:
            pass

        cur = conn.execute(
            """
            INSERT INTO collaboration_groups (name, description, project_id, project_name, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "Core iOS Migration Squad",
                "Primary cross-functional team handling Android XML/Kotlin migration to SwiftUI and iOS verification.",
                project_id,
                project_name,
                "System Admin",
                now,
            ),
        )
        group_id = cur.lastrowid

        try:
            users = conn.execute("SELECT id, name, role FROM users ORDER BY id ASC").fetchall()
            for u in users:
                u_role = (u["role"] or "user").lower()
                g_role = "Lead" if u_role == "admin" else ("Verifier" if u_role == "verifier" else "Developer")
                conn.execute(
                    """
                    INSERT OR IGNORE INTO group_members (group_id, user_id, group_role, added_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (group_id, u["id"], g_role, now),
                )

            if users:
                first_user = users[0]
                conn.execute(
                    """
                    INSERT INTO group_messages (
                        group_id, sender_id, sender_name, sender_role, message_text, attachment_ref, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        group_id,
                        first_user["id"],
                        first_user["name"],
                        first_user["role"] or "admin",
                        "Welcome to the Core iOS Migration Squad workspace. Share SwiftUI translation updates and verification notes here.",
                        "",
                        now,
                    ),
                )
        except sqlite3.OperationalError:
            pass

        conn.commit()

    def _require_admin(self, actor_role: str):
        if (actor_role or "").strip().lower() != "admin":
            raise PermissionError("Only Administrators can perform this collaboration group action.")

    def _safe_one(self, conn, query: str, params: tuple = ()):
        try:
            return conn.execute(query, params).fetchone()
        except sqlite3.OperationalError:
            return None

    def _safe_all(self, conn, query: str, params: tuple = ()) -> list:
        try:
            return conn.execute(query, params).fetchall()
        except sqlite3.OperationalError:
            return []

    # =========================================================
    # UC-46: CREATE & UPDATE COLLABORATION GROUP (ADMIN)
    # =========================================================
    def create_group(
        self,
        name: str,
        description: str = "",
        project_id=None,
        project_name: str = "",
        member_ids: list = None,
        created_by: str = "Admin",
        actor_role: str = "admin",
    ) -> dict:
        self._require_admin(actor_role)
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Collaboration group name is required.")

        clean_desc = (description or "").strip()
        resolved_proj_id = int(project_id) if project_id not in (None, "", 0, "0") else None
        resolved_proj_name = (project_name or "").strip()

        with self._get_conn() as conn:
            existing = conn.execute(
                "SELECT id FROM collaboration_groups WHERE LOWER(name) = LOWER(?)",
                (clean_name,),
            ).fetchone()
            if existing:
                raise ValueError(f"A collaboration group named '{clean_name}' already exists.")

            if resolved_proj_id and not resolved_proj_name:
                proj = self._safe_one(
                    conn, "SELECT name FROM projects WHERE id = ?", (resolved_proj_id,)
                )
                if proj:
                    resolved_proj_name = proj["name"]

            now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            cur = conn.execute(
                """
                INSERT INTO collaboration_groups (
                    name, description, project_id, project_name, created_by, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_name,
                    clean_desc,
                    resolved_proj_id,
                    resolved_proj_name,
                    created_by or "Admin",
                    now,
                ),
            )
            group_id = cur.lastrowid

            if member_ids and isinstance(member_ids, list):
                for uid in member_ids:
                    try:
                        uid_int = int(uid)
                        u_row = self._safe_one(
                            conn, "SELECT id, role FROM users WHERE id = ?", (uid_int,)
                        )
                        if u_row:
                            g_role = (
                                "Verifier"
                                if (u_row["role"] or "").lower() == "verifier"
                                else ("Lead" if (u_row["role"] or "").lower() == "admin" else "Developer")
                            )
                            conn.execute(
                                """
                                INSERT OR IGNORE INTO group_members (group_id, user_id, group_role, added_at)
                                VALUES (?, ?, ?, ?)
                                """,
                                (group_id, uid_int, g_role, now),
                            )
                    except (TypeError, ValueError):
                        continue

            conn.commit()

        return self.get_group_details(group_id)

    def update_group(
        self,
        group_id: int,
        name: str = None,
        description: str = None,
        project_id=None,
        project_name: str = None,
        actor_role: str = "admin",
    ) -> dict:
        self._require_admin(actor_role)
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM collaboration_groups WHERE id = ?", (group_id,)
            ).fetchone()
            if not row:
                raise LookupError("Collaboration group not found.")

            next_name = (name if name is not None else row["name"]).strip()
            if not next_name:
                raise ValueError("Group name cannot be empty.")

            next_desc = (description if description is not None else row["description"]).strip()
            next_proj_id = (
                int(project_id)
                if project_id not in (None, "", 0, "0")
                else (None if project_id in ("", 0, "0") else row["project_id"])
            )
            next_proj_name = (
                project_name.strip() if project_name is not None else row["project_name"]
            )

            if next_proj_id and (project_name is None or not next_proj_name):
                proj = self._safe_one(
                    conn, "SELECT name FROM projects WHERE id = ?", (next_proj_id,)
                )
                if proj:
                    next_proj_name = proj["name"]

            conn.execute(
                """
                UPDATE collaboration_groups
                SET name = ?, description = ?, project_id = ?, project_name = ?
                WHERE id = ?
                """,
                (next_name, next_desc, next_proj_id, next_proj_name, group_id),
            )
            conn.commit()

        return self.get_group_details(group_id)

    def delete_group(self, group_id: int, actor_role: str = "admin"):
        self._require_admin(actor_role)
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT id FROM collaboration_groups WHERE id = ?", (group_id,)
            ).fetchone()
            if not row:
                raise LookupError("Collaboration group not found.")
            conn.execute("DELETE FROM group_messages WHERE group_id = ?", (group_id,))
            conn.execute("DELETE FROM group_members WHERE group_id = ?", (group_id,))
            conn.execute("DELETE FROM collaboration_groups WHERE id = ?", (group_id,))
            conn.commit()

    # =========================================================
    # UC-47 & UC-48: ASSIGN / REMOVE USERS IN GROUP (ADMIN)
    # =========================================================
    def assign_user_to_group(
        self,
        group_id: int,
        user_id: int,
        group_role: str = "Developer",
        actor_role: str = "admin",
    ) -> dict:
        self._require_admin(actor_role)
        with self._get_conn() as conn:
            grp = conn.execute(
                "SELECT id FROM collaboration_groups WHERE id = ?", (group_id,)
            ).fetchone()
            if not grp:
                raise LookupError("Collaboration group not found.")

            user_row = self._safe_one(
                conn, "SELECT id, name, status FROM users WHERE id = ?", (int(user_id),)
            )
            if not user_row:
                raise LookupError("Selected user account was not found.")

            clean_role = (group_role or "Developer").strip() or "Developer"
            now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                """
                INSERT INTO group_members (group_id, user_id, group_role, added_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(group_id, user_id) DO UPDATE SET group_role = excluded.group_role
                """,
                (group_id, int(user_id), clean_role, now),
            )
            conn.commit()

        return self.get_group_details(group_id)

    def remove_user_from_group(
        self, group_id: int, user_id: int, actor_role: str = "admin"
    ) -> dict:
        self._require_admin(actor_role)
        with self._get_conn() as conn:
            grp = conn.execute(
                "SELECT id FROM collaboration_groups WHERE id = ?", (group_id,)
            ).fetchone()
            if not grp:
                raise LookupError("Collaboration group not found.")

            deleted = conn.execute(
                "DELETE FROM group_members WHERE group_id = ? AND user_id = ?",
                (group_id, int(user_id)),
            ).rowcount
            if deleted == 0:
                raise LookupError("User is not currently assigned to this group.")
            conn.commit()

        return self.get_group_details(group_id)

    # =========================================================
    # UC-49: VIEW GROUP MEMBERS (USER / ADMIN)
    # =========================================================
    def get_group_members(self, group_id: int) -> list:
        with self._get_conn() as conn:
            rows = self._safe_all(
                conn,
                """
                SELECT
                    gm.id AS membership_id,
                    gm.group_id,
                    gm.user_id,
                    gm.group_role,
                    gm.added_at,
                    u.name,
                    u.email,
                    u.role AS system_role,
                    u.status AS account_status
                FROM group_members gm
                JOIN users u ON u.id = gm.user_id
                WHERE gm.group_id = ?
                ORDER BY
                    CASE gm.group_role
                        WHEN 'Lead' THEN 1
                        WHEN 'Verifier' THEN 2
                        ELSE 3
                    END,
                    u.name ASC
                """,
                (group_id,),
            )
        return [dict(r) for r in rows]

    # =========================================================
    # UC-50: VIEW GROUP PROJECT PROGRESS (USER / ADMIN)
    # =========================================================
    def get_group_project_progress(self, group_id: int) -> dict:
        with self._get_conn() as conn:
            grp = conn.execute(
                "SELECT * FROM collaboration_groups WHERE id = ?", (group_id,)
            ).fetchone()
            if not grp:
                raise LookupError("Collaboration group not found.")

            project_id = grp["project_id"]
            project_name = (grp["project_name"] or "").strip()

            project_row = None
            if project_id:
                project_row = self._safe_one(
                    conn,
                    "SELECT id, name, source_type, total_files, created_at FROM projects WHERE id = ?",
                    (project_id,),
                )
            if not project_row and project_name:
                project_row = self._safe_one(
                    conn,
                    "SELECT id, name, source_type, total_files, created_at FROM projects WHERE LOWER(name) LIKE LOWER(?) ORDER BY id DESC LIMIT 1",
                    (f"%{project_name}%",),
                )

            effective_name = (project_row["name"] if project_row else project_name) or grp["name"]

            report_row = self._safe_one(
                conn,
                """
                SELECT * FROM migration_reports
                WHERE LOWER(project_name) = LOWER(?)
                   OR LOWER(project_name) LIKE LOWER(?)
                ORDER BY id DESC LIMIT 1
                """,
                (effective_name, f"%{effective_name}%"),
            )

            build_row = self._safe_one(
                conn,
                """
                SELECT * FROM generated_projects
                WHERE (? IS NOT NULL AND source_project_id = ?)
                   OR LOWER(app_name) = LOWER(?)
                   OR LOWER(app_name) LIKE LOWER(?)
                ORDER BY id DESC LIMIT 1
                """,
                (
                    project_row["id"] if project_row else None,
                    project_row["id"] if project_row else None,
                    effective_name,
                    f"%{effective_name}%",
                ),
            )

            ver_row = self._safe_one(
                conn,
                """
                SELECT * FROM verification_reports
                WHERE LOWER(app_name) = LOWER(?)
                   OR LOWER(app_name) LIKE LOWER(?)
                ORDER BY id DESC LIMIT 1
                """,
                (effective_name, f"%{effective_name}%"),
            )

            msg_count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM group_messages WHERE group_id = ?",
                (group_id,),
            ).fetchone()
            message_count = msg_count_row["cnt"] if msg_count_row else 0

        # Calculate 5-stage migration lifecycle milestones
        has_import = project_row is not None or report_row is not None
        has_translation = report_row is not None and (report_row["total_files"] or 0) > 0
        has_build = build_row is not None
        has_verification = ver_row is not None
        is_approved = (
            ver_row is not None
            and (ver_row["verifier_status"] or "").lower() in ("approved", "conditional approval")
        )

        stages = [
            {
                "key": "import",
                "label": "1. Android Source Import & Structure Analysis",
                "completed": has_import,
                "detail": (
                    f"{project_row['total_files']} source files ({project_row['source_type']})"
                    if project_row
                    else ("Matched in migration logs" if has_import else "Awaiting project import")
                ),
            },
            {
                "key": "translation",
                "label": "2. Code Mapping & SwiftUI / Swift Translation",
                "completed": has_translation,
                "detail": (
                    f"{report_row['total_files']} files converted ({report_row['total_loc']} Swift LOC)"
                    if has_translation
                    else "Pending translation pipeline run"
                ),
            },
            {
                "key": "build",
                "label": "3. iOS Xcode Project Generation",
                "completed": has_build,
                "detail": (
                    f"Build v{build_row['revision']} · iOS {build_row['ios_target']}+ ({build_row['bundle_id']})"
                    if has_build
                    else "Pending Xcode package generation"
                ),
            },
            {
                "key": "verification",
                "label": "4. Automated Static & Syntax Verification",
                "completed": has_verification,
                "detail": (
                    f"Score {ver_row['overall_score']}% ({ver_row['automated_status']})"
                    if has_verification
                    else "Pending verification check"
                ),
            },
            {
                "key": "signoff",
                "label": "5. Verifier Sign-Off & Release Approval",
                "completed": is_approved,
                "detail": (
                    f"{ver_row['verifier_status']} by {ver_row['verifier_name'] or 'Verifier'}"
                    if ver_row
                    else "Awaiting verifier review"
                ),
            },
        ]

        completed_stages = sum(1 for s in stages if s["completed"])
        progress_percent = round((completed_stages / len(stages)) * 100)

        return {
            "group_id": group_id,
            "group_name": grp["name"],
            "project_id": project_row["id"] if project_row else project_id,
            "project_name": effective_name,
            "progress_percent": progress_percent,
            "completed_stages": completed_stages,
            "total_stages": len(stages),
            "stages": stages,
            "metrics": {
                "source_files": project_row["total_files"] if project_row else (report_row["total_files"] if report_row else 0),
                "converted_files": report_row["total_files"] if report_row else 0,
                "swift_loc": report_row["total_loc"] if report_row else 0,
                "evaluation_score": (
                    ver_row["overall_score"]
                    if ver_row
                    else (report_row["evaluation_score"] if report_row else 0)
                ),
                "build_revision": build_row["revision"] if build_row else 0,
                "verification_status": (
                    ver_row["verifier_status"]
                    if ver_row
                    else (report_row["verifier_status"] if report_row else "Not Started")
                ),
                "discussion_messages": message_count,
            },
        }

    # =========================================================
    # LIST & INSPECT GROUPS (USER / ADMIN)
    # =========================================================
    def list_groups(self, user_id=None, role: str = "user") -> list:
        is_admin = (role or "").strip().lower() == "admin"
        with self._get_conn() as conn:
            if is_admin or user_id in (None, "", 0, "0"):
                rows = conn.execute(
                    "SELECT * FROM collaboration_groups ORDER BY id DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT cg.*
                    FROM collaboration_groups cg
                    JOIN group_members gm ON gm.group_id = cg.id
                    WHERE gm.user_id = ?
                    ORDER BY cg.id DESC
                    """,
                    (int(user_id),),
                ).fetchall()

        groups = []
        for r in rows:
            groups.append(self.get_group_details(r["id"]))
        return groups

    def get_group_details(self, group_id: int) -> dict:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM collaboration_groups WHERE id = ?", (group_id,)
            ).fetchone()
            if not row:
                raise LookupError("Collaboration group not found.")
            msg_count = conn.execute(
                "SELECT COUNT(*) FROM group_messages WHERE group_id = ?", (group_id,)
            ).fetchone()[0]

        members = self.get_group_members(group_id)
        progress = self.get_group_project_progress(group_id)
        item = dict(row)
        item["members"] = members
        item["member_count"] = len(members)
        item["message_count"] = msg_count
        item["progress"] = progress
        return item

    # =========================================================
    # UC-51 & UC-52: GROUP CHAT MESSAGING & HISTORY (USER)
    # =========================================================
    def send_group_message(
        self,
        group_id: int,
        sender_id: int,
        sender_name: str,
        sender_role: str = "user",
        message_text: str = "",
        attachment_ref: str = "",
    ) -> dict:
        clean_msg = (message_text or "").strip()
        if not clean_msg:
            raise ValueError("Message text cannot be empty.")

        with self._get_conn() as conn:
            grp = conn.execute(
                "SELECT id FROM collaboration_groups WHERE id = ?", (group_id,)
            ).fetchone()
            if not grp:
                raise LookupError("Collaboration group not found.")

            is_admin = (sender_role or "").strip().lower() == "admin"
            if not is_admin:
                member = conn.execute(
                    "SELECT id FROM group_members WHERE group_id = ? AND user_id = ?",
                    (group_id, int(sender_id)),
                ).fetchone()
                if not member:
                    raise PermissionError(
                        "You are not assigned to this collaboration group. Ask an Admin to assign you first."
                    )

            now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            cur = conn.execute(
                """
                INSERT INTO group_messages (
                    group_id, sender_id, sender_name, sender_role, message_text, attachment_ref, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    group_id,
                    int(sender_id or 0),
                    (sender_name or "Team Member").strip(),
                    (sender_role or "user").strip().lower(),
                    clean_msg,
                    (attachment_ref or "").strip(),
                    now,
                ),
            )
            msg_id = cur.lastrowid
            conn.commit()

            saved = conn.execute(
                "SELECT * FROM group_messages WHERE id = ?", (msg_id,)
            ).fetchone()
        return dict(saved)

    def get_group_chat_history(self, group_id: int, search: str = "", limit: int = 100) -> list:
        with self._get_conn() as conn:
            grp = conn.execute(
                "SELECT id FROM collaboration_groups WHERE id = ?", (group_id,)
            ).fetchone()
            if not grp:
                raise LookupError("Collaboration group not found.")

            if search and search.strip():
                term = f"%{search.strip().lower()}%"
                rows = conn.execute(
                    """
                    SELECT * FROM group_messages
                    WHERE group_id = ?
                      AND (LOWER(message_text) LIKE ? OR LOWER(sender_name) LIKE ? OR LOWER(attachment_ref) LIKE ?)
                    ORDER BY id ASC
                    LIMIT ?
                    """,
                    (group_id, term, term, term, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM group_messages
                    WHERE group_id = ?
                    ORDER BY id ASC
                    LIMIT ?
                    """,
                    (group_id, limit),
                ).fetchall()

        return [dict(r) for r in rows]