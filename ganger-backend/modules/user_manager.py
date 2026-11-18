# ganger-backend/modules/user_manager.py
import os
import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash


class UserManager:
    """
    Handles Module 1 (User Management):
    UC-01 Login, UC-02 Logout, UC-03 Create User, UC-04 Deactivate User,
    UC-05 Delete User, UC-06 Reset Password, UC-07 Edit User Profile.
    """

    def __init__(self, db_path=None):
        if db_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            db_path = os.path.join(base_dir, "ganger.db")
        self.db_path = db_path
        self._init_db()
        self._seed_default_users()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    member_role TEXT NOT NULL DEFAULT 'Developer',
                    team TEXT NOT NULL DEFAULT 'Team Beta',
                    status TEXT NOT NULL DEFAULT 'Active',
                    avatar_color TEXT NOT NULL DEFAULT '#7C3AED',
                    bio TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _compute_initials(self, name: str) -> str:
        parts = [p for p in (name or "").strip().split() if p]
        if not parts:
            return "U"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    def _serialize_user(self, row) -> dict:
        if not row:
            return None
        initials = "AD" if row["email"] == "admin@ganger.io" else self._compute_initials(row["name"])
        return {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "role": row["role"],               # 'admin' or 'user' (controls route/sidebar permissions)
            "memberRole": row["member_role"],  # 'Administrator', 'Developer', 'Verifier'
            "team": row["team"],
            "status": row["status"],           # 'Active' or 'Deactivated'
            "initials": initials,
            "avatarColor": row["avatar_color"],
            "bio": row["bio"] or "",
            "createdAt": row["created_at"],
        }

    def _seed_default_users(self):
        with self._get_conn() as conn:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count > 0:
                return

            now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            seed_users = [
                (
                    "Admin User",
                    "admin@ganger.io",
                    generate_password_hash("password"),
                    "admin",
                    "Administrator",
                    "Platform Administration",
                    "Active",
                    "#EF4444",
                    "System administrator overseeing Ganger migrations and user access.",
                    now,
                ),
                (
                    "Daniel Azizi",
                    "daniel@team.com",
                    generate_password_hash("password"),
                    "user",
                    "Developer",
                    "Team Beta",
                    "Active",
                    "#7C3AED",
                    "Android-to-iOS migration developer focusing on SwiftUI and MVVM.",
                    now,
                ),
                (
                    "Raj Tan",
                    "raj@team.com",
                    generate_password_hash("password"),
                    "user",
                    "Verifier",
                    "Team Beta",
                    "Active",
                    "#3B82F6",
                    "iOS QA & code verifier validating Xcode builds and Simulator runs.",
                    now,
                ),
                (
                    "Sara Kim",
                    "sara@team.com",
                    generate_password_hash("password"),
                    "user",
                    "Developer",
                    "Team Beta",
                    "Active",
                    "#10B981",
                    "Mobile engineer specializing in XML layout conversion and UI testing.",
                    now,
                ),
            ]

            conn.executemany(
                """
                INSERT INTO users (name, email, password_hash, role, member_role, team, status, avatar_color, bio, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                seed_users,
            )
            conn.commit()

    # UC-01: Login
    def authenticate(self, email: str, password: str):
        email = (email or "").strip().lower()
        if not email or not password:
            raise ValueError("Email and password are required.")

        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE LOWER(email) = ?", (email,)).fetchone()

        if not row or not check_password_hash(row["password_hash"], password):
            raise PermissionError("Invalid email or password.")

        if row["status"] != "Active":
            raise PermissionError("This account has been deactivated. Please contact your administrator.")

        return self._serialize_user(row)

    # List all users
    def list_users(self) -> list:
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM users ORDER BY id ASC").fetchall()
        return [self._serialize_user(r) for r in rows]

    def get_user(self, user_id: int):
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise LookupError("User not found.")
        return self._serialize_user(row)

    # UC-03: Create User Account (Admin)
    def create_user(self, data: dict) -> dict:
        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        role = (data.get("role") or "user").strip().lower()
        member_role = (data.get("memberRole") or ("Administrator" if role == "admin" else "Developer")).strip()
        team = (data.get("team") or "Team Beta").strip()
        avatar_color = (data.get("avatarColor") or "#7C3AED").strip()
        bio = (data.get("bio") or "").strip()

        if not name or not email or not password:
            raise ValueError("Name, email, and password are required.")
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters.")
        if role not in ("user", "admin"):
            role = "user"

        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with self._get_conn() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role, member_role, team, status, avatar_color, bio, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'Active', ?, ?, ?)
                    """,
                    (name, email, generate_password_hash(password), role, member_role, team, avatar_color, bio, now),
                )
                conn.commit()
                new_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError("A user with this email address already exists.")

        return self.get_user(new_id)

    # UC-04: Deactivate / Activate User Account (Admin)
    def set_user_status(self, user_id: int, status: str) -> dict:
        if status not in ("Active", "Deactivated"):
            raise ValueError("Status must be 'Active' or 'Deactivated'.")

        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")
            conn.execute("UPDATE users SET status = ? WHERE id = ?", (status, user_id))
            conn.commit()

        return self.get_user(user_id)

    # UC-05: Delete User Account (Admin)
    def delete_user(self, user_id: int) -> bool:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
        return True

    # UC-06: Reset User Password (Admin reset by user ID)
    def admin_reset_password(self, user_id: int, new_password: str) -> dict:
        if not new_password or len(new_password) < 6:
            raise ValueError("New password must be at least 6 characters.")

        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(new_password), user_id),
            )
            conn.commit()

        return self.get_user(user_id)

    # UC-06: Reset User Password (Self-service via email on Login page)
    def reset_password_by_email(self, email: str, new_password: str) -> dict:
        email = (email or "").strip().lower()
        if not email:
            raise ValueError("Email is required.")
        if not new_password or len(new_password) < 6:
            raise ValueError("New password must be at least 6 characters.")

        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE LOWER(email) = ?", (email,)).fetchone()
            if not row:
                raise LookupError("No account found with that email address.")
            if row["status"] != "Active":
                raise PermissionError("Deactivated accounts cannot reset passwords. Contact your administrator.")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(new_password), row["id"]),
            )
            conn.commit()
            user_id = row["id"]

        return self.get_user(user_id)

    # UC-06: Change User Password (Authenticated User verifying current password)
    def change_password(self, user_id: int, current_password: str, new_password: str) -> dict:
        if not current_password or not new_password:
            raise ValueError("Current password and new password are required.")
        if len(new_password) < 6:
            raise ValueError("New password must be at least 6 characters.")

        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")
            if not check_password_hash(row["password_hash"], current_password):
                raise PermissionError("Current password is incorrect.")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(new_password), user_id),
            )
            conn.commit()

        return self.get_user(user_id)

    # UC-07: Edit User Profile (User / Admin)
    def update_profile(self, user_id: int, data: dict) -> dict:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")

            name = (data.get("name") if data.get("name") is not None else row["name"]).strip()
            email = (data.get("email") if data.get("email") is not None else row["email"]).strip().lower()
            team = (data.get("team") if data.get("team") is not None else row["team"]).strip()
            member_role = (data.get("memberRole") if data.get("memberRole") is not None else row["member_role"]).strip()
            avatar_color = (data.get("avatarColor") if data.get("avatarColor") is not None else row["avatar_color"]).strip()
            bio = (data.get("bio") if data.get("bio") is not None else (row["bio"] or "")).strip()
            role = (data.get("role") if data.get("role") in ("user", "admin") else row["role"])

            if not name or not email:
                raise ValueError("Name and email cannot be empty.")

            try:
                conn.execute(
                    """
                    UPDATE users
                    SET name = ?, email = ?, role = ?, member_role = ?, team = ?, avatar_color = ?, bio = ?
                    WHERE id = ?
                    """,
                    (name, email, role, member_role, team, avatar_color, bio, user_id),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                raise ValueError("Another user is already using that email address.")

        return self.get_user(user_id)