# ganger-backend/modules/user_manager.py
import os
import sqlite3
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash


class UserManager:
    """
    Module 1: User Management & Authentication
    - Starts with an empty `users` table (no hardcoded dummy accounts).
    - Supports one-time, self-locking initial admin creation (CLI or /setup).
    """

    VALID_ROLES = {"admin", "user", "verifier"}
    VALID_STATUSES = {"Active", "Inactive"}

    def __init__(self, db_path=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.db_path = db_path or os.path.join(base_dir, "ganger.db")
        self._init_db()

    def _get_conn(self, autocommit=False):
        conn = sqlite3.connect(
            self.db_path,
            isolation_level=None if autocommit else "",
        )
        conn.row_factory = sqlite3.Row
        return conn

    def _now(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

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
                    status TEXT NOT NULL DEFAULT 'Active',
                    avatar_color TEXT NOT NULL DEFAULT '#7C3AED',
                    bio TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
            if "avatar_color" not in cols:
                conn.execute("ALTER TABLE users ADD COLUMN avatar_color TEXT NOT NULL DEFAULT '#7C3AED'")
            if "bio" not in cols:
                conn.execute("ALTER TABLE users ADD COLUMN bio TEXT NOT NULL DEFAULT ''")
            conn.commit()

    def _make_initials(self, name: str) -> str:
        parts = [p[0].upper() for p in (name or "").strip().split() if p]
        return "".join(parts[:2]) or "U"

    def _sanitize(self, row) -> dict:
        if not row:
            return None
        d = dict(row)
        d.pop("password_hash", None)
        d["avatarColor"] = d.get("avatar_color") or "#7C3AED"
        d["bio"] = d.get("bio") or ""
        d["initials"] = self._make_initials(d.get("name", ""))
        d["createdAt"] = d.get("created_at", "")
        return d

    def _active_admin_count(self, conn) -> int:
        return conn.execute(
            "SELECT COUNT(*) FROM users WHERE LOWER(role) = 'admin' AND LOWER(status) = 'active'"
        ).fetchone()[0]

    # =========================================================
    # ONE-TIME INITIAL ADMIN SETUP (SELF-LOCKING)
    # =========================================================
    def needs_initial_setup(self) -> bool:
        with self._get_conn() as conn:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        return count == 0

    def create_initial_admin(self, name: str, email: str, password: str) -> dict:
        clean_name = (name or "").strip()
        clean_email = (email or "").strip().lower()

        if not clean_name:
            raise ValueError("Administrator name is required.")
        if not clean_email or "@" not in clean_email:
            raise ValueError("A valid administrator email address is required.")
        if not password or len(password) < 8:
            raise ValueError("Password must be at least 8 characters long.")

        conn = self._get_conn(autocommit=True)
        try:
            conn.execute("BEGIN IMMEDIATE")
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count > 0:
                conn.execute("ROLLBACK")
                raise PermissionError(
                    "Initial setup is permanently locked because an administrator account already exists."
                )

            cur = conn.execute(
                """
                INSERT INTO users (name, email, password_hash, role, status, avatar_color, bio, created_at)
                VALUES (?, ?, ?, 'admin', 'Active', '#7C3AED', '', ?)
                """,
                (clean_name, clean_email, generate_password_hash(password), self._now()),
            )
            admin_id = cur.lastrowid
            conn.execute("COMMIT")
            row = conn.execute("SELECT * FROM users WHERE id = ?", (admin_id,)).fetchone()
            return self._sanitize(row)
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    # =========================================================
    # UC-01: UNIFIED AUTHENTICATION
    # =========================================================
    def authenticate(self, email: str, password: str) -> dict:
        clean_email = (email or "").strip().lower()
        if not clean_email or not password:
            raise ValueError("Email and password are required.")

        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = ?", (clean_email,)
            ).fetchone()

        if not row or not check_password_hash(row["password_hash"], password):
            raise ValueError("Invalid email or password.")

        if (row["status"] or "").lower() != "active":
            raise PermissionError("This account is deactivated. Contact an administrator.")

        return self._sanitize(row)

    # =========================================================
    # UC-03 TO UC-07: USER MANAGEMENT OPERATIONS
    # =========================================================
    def list_users(self) -> list:
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM users ORDER BY id ASC").fetchall()
        return [self._sanitize(r) for r in rows]

    def get_user(self, user_id: int) -> dict:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise LookupError("User not found.")
        return self._sanitize(row)

    def create_user(self, data: dict) -> dict:
        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        role = (data.get("role") or "user").strip().lower()
        status = data.get("status") or "Active"
        avatar_color = (data.get("avatarColor") or data.get("avatar_color") or "#7C3AED").strip()
        bio = (data.get("bio") or "").strip()

        if not name or not email or "@" not in email:
            raise ValueError("Valid name and email are required.")
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters.")
        if role not in self.VALID_ROLES:
            raise ValueError(f"Invalid role '{role}'.")
        if status not in self.VALID_STATUSES:
            status = "Active"

        with self._get_conn() as conn:
            exists = conn.execute(
                "SELECT id FROM users WHERE LOWER(email) = ?", (email,)
            ).fetchone()
            if exists:
                raise ValueError("An account with this email already exists.")

            cur = conn.execute(
                """
                INSERT INTO users (name, email, password_hash, role, status, avatar_color, bio, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (name, email, generate_password_hash(password), role, status, avatar_color, bio, self._now()),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return self._sanitize(row)

    def update_profile(self, user_id: int, data: dict) -> dict:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")

            next_name = (data["name"] if "name" in data else row["name"] or "").strip()
            next_email = (data["email"] if "email" in data else row["email"] or "").strip().lower()
            next_role = (data.get("role") or row["role"]).strip().lower()
            next_color = (
                data.get("avatarColor")
                or data.get("avatar_color")
                or row["avatar_color"]
                or "#7C3AED"
            ).strip()
            next_bio = (data["bio"] if "bio" in data else (row["bio"] or "")).strip()

            if not next_name:
                raise ValueError("Full name is required.")
            if not next_email or "@" not in next_email:
                raise ValueError("A valid email address is required.")
            if next_role not in self.VALID_ROLES:
                next_role = row["role"]

            if (
                row["role"].lower() == "admin"
                and next_role != "admin"
                and self._active_admin_count(conn) <= 1
            ):
                raise ValueError("Cannot change role of the last active administrator.")

            dup = conn.execute(
                "SELECT id FROM users WHERE LOWER(email) = ? AND id != ?",
                (next_email, user_id),
            ).fetchone()
            if dup:
                raise ValueError("Email is already in use by another account.")

            conn.execute(
                """
                UPDATE users
                SET name = ?, email = ?, role = ?, avatar_color = ?, bio = ?
                WHERE id = ?
                """,
                (next_name, next_email, next_role, next_color, next_bio, user_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._sanitize(updated)

    def set_user_status(self, user_id: int, status: str) -> dict:
        if status not in self.VALID_STATUSES:
            raise ValueError("Status must be 'Active' or 'Inactive'.")
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")
            if (
                status == "Inactive"
                and row["role"].lower() == "admin"
                and row["status"].lower() == "active"
                and self._active_admin_count(conn) <= 1
            ):
                raise ValueError("Cannot deactivate the last active administrator.")
            conn.execute("UPDATE users SET status = ? WHERE id = ?", (status, user_id))
            conn.commit()
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._sanitize(updated)

    def delete_user(self, user_id: int):
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")
            if (
                row["role"].lower() == "admin"
                and row["status"].lower() == "active"
                and self._active_admin_count(conn) <= 1
            ):
                raise ValueError("Cannot delete the last active administrator.")
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()

    def admin_reset_password(self, user_id: int, new_password: str) -> dict:
        if not new_password or len(new_password) < 8:
            raise ValueError("New password must be at least 8 characters.")
        with self._get_conn() as conn:
            row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(new_password), user_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._sanitize(updated)

    def change_password(self, user_id: int, current_password: str, new_password: str) -> dict:
        if not new_password or len(new_password) < 8:
            raise ValueError("New password must be at least 8 characters.")
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise LookupError("User not found.")
            if not check_password_hash(row["password_hash"], current_password or ""):
                raise PermissionError("Current password is incorrect.")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(new_password), user_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._sanitize(updated)

    def reset_password_by_email(self, email: str, new_password: str) -> dict:
        clean_email = (email or "").strip().lower()
        if not new_password or len(new_password) < 8:
            raise ValueError("New password must be at least 8 characters.")
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = ?", (clean_email,)
            ).fetchone()
            if not row:
                raise LookupError("No account found with that email address.")
            if (row["status"] or "").lower() != "active":
                raise PermissionError("Cannot reset password for an inactive account.")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(new_password), row["id"]),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        return self._sanitize(updated)