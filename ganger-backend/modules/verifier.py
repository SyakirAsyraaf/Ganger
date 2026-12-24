# ganger-backend/modules/verifier.py
import os
import re
import sqlite3
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime
from werkzeug.utils import secure_filename

# Comments and string literals, matched together so "//" inside a URL string is not read as a comment
_COMMENT_OR_STRING = re.compile(
    r'"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|/\*[\s\S]*?\*/|//[^\n]*'
)

# Constructs that are valid Java but never valid Swift
_LEFTOVER_JAVA = re.compile(
    r"^\s*(?:(?:public|private|protected)\s+(?:(?:static|final|abstract)\s+)*"
    r"(?!func\b|var\b|let\b|class\b|struct\b|enum\b|init\b|static\b|final\b|override\b|protocol\b|extension\b|typealias\b|convenience\b|required\b|subscript\b|lazy\b|weak\b|actor\b)"
    r"[A-Za-z_][\w<>\[\]]*\s+\w+\s*[;=(]|\s*implements\s+\w+|@Override\b)",
    re.MULTILINE,
)


def _strip_comments_and_strings(content: str) -> str:
    """Blank out comments and string contents while keeping line numbers."""

    def blank(m):
        token = m.group(0)
        newlines = "\n" * token.count("\n")
        return '""' + newlines if token.startswith('"') else newlines

    return _COMMENT_OR_STRING.sub(blank, content)


class CodeVerifier:
    """
    Handles Module 6: Code Verification and Validation
    - UC-32 Run Static Code Analysis
    - UC-33 Run Syntax Validation
    - UC-34 View Verification Report and Score
    - UC-35 View Conversion Errors and Warnings
    - UC-36 Verifier Reviews and Submits Result
    - UC-37 Upload Verification Proof
    - UC-38 View Verification Status
    """

    ALLOWED_PROOF_EXTENSIONS = {
        ".png",
        ".jpg",
        ".jpeg",
        ".pdf",
        ".log",
        ".txt",
        ".md",
        ".zip",
    }

    def __init__(self, db_path=None, proofs_dir=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.db_path = db_path or os.path.join(base_dir, "ganger.db")
        self.proofs_dir = proofs_dir or os.path.join(base_dir, "verification_proofs")
        os.makedirs(self.proofs_dir, exist_ok=True)
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS verification_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    generated_project_id INTEGER,
                    app_name TEXT NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1,
                    overall_score INTEGER NOT NULL DEFAULT 0,
                    syntax_score INTEGER NOT NULL DEFAULT 0,
                    static_score INTEGER NOT NULL DEFAULT 0,
                    files_checked INTEGER NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    warning_count INTEGER NOT NULL DEFAULT 0,
                    automated_status TEXT NOT NULL DEFAULT 'Pending',
                    verifier_status TEXT NOT NULL DEFAULT 'Pending Review',
                    verifier_name TEXT NOT NULL DEFAULT '',
                    verifier_notes TEXT NOT NULL DEFAULT '',
                    reviewed_at TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS verification_issues (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_id INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    rule_code TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    line_number INTEGER NOT NULL DEFAULT 1,
                    message TEXT NOT NULL,
                    suggestion TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (report_id) REFERENCES verification_reports(id) ON DELETE CASCADE
                )
                """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS verification_proofs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_id INTEGER NOT NULL,
                    file_name TEXT NOT NULL,
                    stored_path TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    file_size INTEGER NOT NULL DEFAULT 0,
                    uploaded_by TEXT NOT NULL DEFAULT 'Verifier',
                    notes TEXT NOT NULL DEFAULT '',
                    uploaded_at TEXT NOT NULL,
                    FOREIGN KEY (report_id) REFERENCES verification_reports(id) ON DELETE CASCADE
                )
                """)
            conn.commit()

    # =========================================================
    # UC-33: Run Syntax Validation
    # =========================================================
    def _validate_swift_syntax(self, rel_path: str, content: str) -> list:
        issues = []
        lines = content.splitlines()

        # Track balanced delimiters across non-comment, non-string characters
        stack = []
        pairs = {"}": "{", ")": "(", "]": "["}
        in_block_comment = False
        in_multiline_string = False

        for line_idx, raw_line in enumerate(lines, start=1):
            i = 0
            n = len(raw_line)
            in_single_string = False

            while i < n:
                two = raw_line[i : i + 2]
                three = raw_line[i : i + 3]

                if in_block_comment:
                    if two == "*/":
                        in_block_comment = False
                        i += 2
                        continue
                    i += 1
                    continue

                if in_multiline_string:
                    if three == '"""':
                        in_multiline_string = False
                        i += 3
                        continue
                    i += 1
                    continue

                if in_single_string:
                    if raw_line[i] == "\\":
                        i += 2
                        continue
                    if raw_line[i] == '"':
                        in_single_string = False
                    i += 1
                    continue

                if two == "//":
                    break
                if two == "/*":
                    in_block_comment = True
                    i += 2
                    continue
                if three == '"""':
                    in_multiline_string = True
                    i += 3
                    continue
                if raw_line[i] == '"':
                    in_single_string = True
                    i += 1
                    continue

                ch = raw_line[i]
                if ch in "{([":
                    stack.append((ch, line_idx))
                elif ch in "})]":
                    expected_open = pairs[ch]
                    if not stack or stack[-1][0] != expected_open:
                        issues.append(
                            {
                                "category": "Syntax",
                                "severity": "Error",
                                "rule_code": "SYN-002",
                                "file_path": rel_path,
                                "line_number": line_idx,
                                "message": f"Unmatched closing delimiter '{ch}' detected.",
                                "suggestion": f"Verify matching '{expected_open}' block closure around line {line_idx}.",
                            }
                        )
                    else:
                        stack.pop()
                i += 1

            if in_single_string:
                issues.append(
                    {
                        "category": "Syntax",
                        "severity": "Error",
                        "rule_code": "SYN-001",
                        "file_path": rel_path,
                        "line_number": line_idx,
                        "message": "Unterminated Swift string literal on line.",
                        "suggestion": 'Close the string literal with a matching double quote (").',
                    }
                )

            stripped = raw_line.strip()
            if not stripped.startswith("//"):
                # Detect leaked Kotlin/Java function or val declarations
                if re.match(
                    r"^(?:private\s+|public\s+|override\s+)?fun\s+\w+\s*\(", stripped
                ):
                    issues.append(
                        {
                            "category": "Syntax",
                            "severity": "Error",
                            "rule_code": "SYN-005",
                            "file_path": rel_path,
                            "line_number": line_idx,
                            "message": "Kotlin 'fun' keyword leaked into Swift output.",
                            "suggestion": "Replace 'fun' with Swift 'func' declaration syntax.",
                        }
                    )

        for unclosed_ch, open_line in stack[:3]:
            issues.append(
                {
                    "category": "Syntax",
                    "severity": "Error",
                    "rule_code": "SYN-002",
                    "file_path": rel_path,
                    "line_number": open_line,
                    "message": f"Unclosed delimiter '{unclosed_ch}' opened on line {open_line}.",
                    "suggestion": "Add the corresponding closing delimiter before end of scope.",
                }
            )

        # Structural SwiftUI View conformance check
        struct_view_match = re.search(r"\bstruct\s+(\w+)\s*:\s*View\b", content)
        if struct_view_match and not re.search(
            r"\bvar\s+body\s*:\s*some\s+View\b", content
        ):
            view_name = struct_view_match.group(1)
            issues.append(
                {
                    "category": "Syntax",
                    "severity": "Error",
                    "rule_code": "SYN-003",
                    "file_path": rel_path,
                    "line_number": 1,
                    "message": f"SwiftUI View '{view_name}' is missing required 'var body: some View'.",
                    "suggestion": "Implement 'var body: some View { ... }' inside the struct.",
                }
            )

        # @main App entry-point check
        if "@main" in content and not re.search(r":\s*App\b", content):
            issues.append(
                {
                    "category": "Syntax",
                    "severity": "Error",
                    "rule_code": "SYN-004",
                    "file_path": rel_path,
                    "line_number": 1,
                    "message": "@main attribute must decorate a struct conforming to SwiftUI 'App'.",
                    "suggestion": "Ensure '@main struct <AppName>App: App' defines 'var body: some Scene'.",
                }
            )

        return issues

    def _validate_plist_syntax(self, rel_path: str, content: str) -> list:
        try:
            ET.fromstring(content.strip())
            return []
        except ET.ParseError as exc:
            return [
                {
                    "category": "Syntax",
                    "severity": "Error",
                    "rule_code": "SYN-006",
                    "file_path": rel_path,
                    "line_number": 1,
                    "message": f"Malformed XML / Info.plist structure: {exc}",
                    "suggestion": "Ensure valid XML tags and closing </plist> root element.",
                }
            ]

    # =========================================================
    # UC-32: Run Static Code Analysis
    # =========================================================
    def _analyze_swift_static(self, rel_path: str, content: str) -> list:
        issues = []
        lines = content.splitlines()
        code = _strip_comments_and_strings(content)
        code_lines = code.split("\n")

        uses_swiftui_types = bool(
            re.search(
                r"\b(View|VStack|HStack|ZStack|Text|Button|TextField|Toggle|NavigationStack|@State|@Published|ObservableObject)\b",
                code,
            )
        )
        has_swiftui_import = bool(
            re.search(r"^\s*import\s+SwiftUI\b", content, re.MULTILINE)
        )
        if (
            uses_swiftui_types
            and not has_swiftui_import
            and not rel_path.endswith("Package.swift")
        ):
            issues.append(
                {
                    "category": "Static Analysis",
                    "severity": "Error",
                    "rule_code": "STA-004",
                    "file_path": rel_path,
                    "line_number": 1,
                    "message": "SwiftUI types or property wrappers used without 'import SwiftUI'.",
                    "suggestion": "Add 'import SwiftUI' at the top of the file.",
                }
            )

        uses_foundation_types = bool(
            re.search(r"\b(URLSession|JSONDecoder|JSONEncoder|URLRequest)\b", code)
        )
        has_foundation_import = bool(
            re.search(r"^\s*import\s+(Foundation|SwiftUI)\b", content, re.MULTILINE)
        )
        if uses_foundation_types and not has_foundation_import:
            issues.append(
                {
                    "category": "Static Analysis",
                    "severity": "Warning",
                    "rule_code": "STA-005",
                    "file_path": rel_path,
                    "line_number": 1,
                    "message": "Foundation networking/serialization APIs used without explicit 'import Foundation'.",
                    "suggestion": "Add 'import Foundation' to avoid module resolution failures.",
                }
            )

        android_leaks = [
            (r"\bandroidx\.", "Leftover AndroidX package reference detected."),
            (r"\bandroid\.\w+", "Leftover Android SDK namespace reference detected."),
            (
                r"\bR\.(id|layout|string|drawable)\.",
                "Unmigrated Android resource identifier (R.*) found.",
            ),
            (
                r"\bfindViewById\b",
                "Imperative Android findViewById() call found in Swift code.",
            ),
            (
                r"\bToast\.makeText\b",
                "Android Toast API found; replace with SwiftUI .alert() or overlay banner.",
            ),
            (
                r"\b(MutableLiveData|LiveData)\b",
                "Android LiveData reference found; migrate to @Published property.",
            ),
        ]

        for line_idx, raw_line in enumerate(lines, start=1):
            stripped = raw_line.strip()

            # Check TODO / stub markers even in comments
            if "TODO:" in stripped or "fatalError(" in stripped:
                issues.append(
                    {
                        "category": "Static Analysis",
                        "severity": "Warning",
                        "rule_code": "STA-003",
                        "file_path": rel_path,
                        "line_number": line_idx,
                        "message": "Placeholder TODO or unimplemented stub handler requires developer review.",
                        "suggestion": "Implement domain action logic before App Store / TestFlight release.",
                    }
                )

            code_line = code_lines[line_idx - 1] if line_idx <= len(code_lines) else ""
            if not code_line.strip():
                continue

            for pattern, desc in android_leaks:
                if re.search(pattern, code_line):
                    issues.append(
                        {
                            "category": "Static Analysis",
                            "severity": "Error",
                            "rule_code": "STA-001",
                            "file_path": rel_path,
                            "line_number": line_idx,
                            "message": desc,
                            "suggestion": "Replace Android-specific API with native Swift / SwiftUI equivalent.",
                        }
                    )

            # Force-unwrap check (e.g., foo!.bar or value!) excluding != and string literals
            if re.search(r"[a-zA-Z0-9_\)\]]!(?!=)", code_line):
                issues.append(
                    {
                        "category": "Static Analysis",
                        "severity": "Warning",
                        "rule_code": "STA-002",
                        "file_path": rel_path,
                        "line_number": line_idx,
                        "message": "Force-unwrap operator (!) risks runtime nil crash in Swift.",
                        "suggestion": "Use safe optional binding ('if let' / 'guard let') or nil-coalescing ('??').",
                    }
                )

            # Insecure cleartext HTTP check (excluding localhost / Apple DTD)
            if (
                "http://" in raw_line
                and "localhost" not in raw_line
                and "127.0.0.1" not in raw_line
                and "apple.com" not in raw_line
            ):
                issues.append(
                    {
                        "category": "Static Analysis",
                        "severity": "Warning",
                        "rule_code": "STA-006",
                        "file_path": rel_path,
                        "line_number": line_idx,
                        "message": "Cleartext HTTP URL blocked by iOS App Transport Security (ATS).",
                        "suggestion": "Upgrade endpoint URL to HTTPS or configure NSAppTransportSecurity in Info.plist.",
                    }
                )

        # Unused @State property check
        for m in re.finditer(r"@State\s+private\s+var\s+(\w+)", content):
            var_name = m.group(1)
            occurrences = len(re.findall(rf"\b{re.escape(var_name)}\b", content))
            if occurrences <= 1:
                issues.append(
                    {
                        "category": "Static Analysis",
                        "severity": "Warning",
                        "rule_code": "STA-007",
                        "file_path": rel_path,
                        "line_number": 1,
                        "message": f"@State property '{var_name}' is declared but never bound in the SwiftUI view.",
                        "suggestion": f"Bind '${var_name}' to a control or remove the unused state variable.",
                    }
                )

        return issues

    def _detect_untranslated(self, rel_path: str, content: str) -> list:
        code = _strip_comments_and_strings(content)
        match = _LEFTOVER_JAVA.search(code)
        if not match:
            return []
        return [
            {
                "category": "Syntax",
                "severity": "Error",
                "rule_code": "SYN-007",
                "file_path": rel_path,
                "line_number": code[: match.end()].count("\n") + 1,
                "message": "File still contains Java code and was not translated to Swift.",
                "suggestion": "Set ANTHROPIC_API_KEY or OPENROUTER_API_KEY and translate again, or port this file by hand.",
            }
        ]

    @staticmethod
    def _score_file(issues: list) -> tuple:
        """Return (syntax_score, static_score) for one file, each 0-100."""
        if any(i["rule_code"] == "SYN-007" for i in issues):
            return 0, 0
        syntax_errors = sum(
            1 for i in issues if i["category"] == "Syntax" and i["severity"] == "Error"
        )
        static_errors = sum(
            1
            for i in issues
            if i["category"] == "Static Analysis" and i["severity"] == "Error"
        )
        static_warnings = sum(
            1
            for i in issues
            if i["category"] == "Static Analysis" and i["severity"] == "Warning"
        )
        return (
            max(0, 100 - syntax_errors * 50),
            max(0, 100 - (static_errors * 25 + static_warnings * 5)),
        )

    # =========================================================
    # UC-32, UC-33, UC-34, UC-35: Execute Full Verification
    # =========================================================
    def run_verification(self, generated_project: dict) -> dict:
        if not generated_project:
            raise ValueError(
                "Generated iOS project data is required to run verification."
            )

        gen_id = generated_project.get("id")
        app_name = generated_project.get("app_name") or "MigratedIOSApp"
        revision = int(generated_project.get("revision") or 1)
        files = generated_project.get("files") or []

        if not files:
            raise ValueError(
                "No generated files found in the selected iOS project build."
            )

        all_issues = []
        file_scores = []

        for f in files:
            rel_path = f.get("relative_path") or f.get("file_name") or "Unknown.swift"
            file_type = (f.get("file_type") or "").lower()
            content = f.get("content") or ""

            if rel_path.endswith(".plist"):
                issues = self._validate_plist_syntax(rel_path, content)
            elif file_type == "swift" or rel_path.endswith(".swift"):
                issues = self._validate_swift_syntax(rel_path, content)
                issues += self._analyze_swift_static(rel_path, content)
                issues += self._detect_untranslated(rel_path, content)
            else:
                continue

            all_issues.extend(issues)
            file_scores.append(self._score_file(issues))

        files_checked = len(file_scores)
        if not files_checked:
            raise ValueError(
                "The selected build has no Swift or plist files to verify."
            )

        error_count = sum(1 for i in all_issues if i["severity"] == "Error")
        warning_count = sum(1 for i in all_issues if i["severity"] == "Warning")

        # Average per file, so one bad file cannot zero a large project
        syntax_score = round(sum(s for s, _ in file_scores) / files_checked)
        static_score = round(sum(s for _, s in file_scores) / files_checked)
        overall_score = round((syntax_score * 0.55) + (static_score * 0.45))

        if error_count == 0 and overall_score >= 85:
            automated_status = "Passed"
        elif error_count == 0:
            automated_status = "Passed with Warnings"
        else:
            automated_status = "Failed"

        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        with self._get_conn() as conn:
            cursor = conn.execute(
                """
                INSERT INTO verification_reports (
                    generated_project_id, app_name, revision, overall_score,
                    syntax_score, static_score, files_checked, error_count,
                    warning_count, automated_status, verifier_status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending Review', ?)
                """,
                (
                    gen_id,
                    app_name,
                    revision,
                    overall_score,
                    syntax_score,
                    static_score,
                    files_checked,
                    error_count,
                    warning_count,
                    automated_status,
                    now,
                ),
            )
            report_id = cursor.lastrowid

            conn.executemany(
                """
                INSERT INTO verification_issues (
                    report_id, category, severity, rule_code, file_path, line_number, message, suggestion
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        report_id,
                        iss["category"],
                        iss["severity"],
                        iss["rule_code"],
                        iss["file_path"],
                        iss["line_number"],
                        iss["message"],
                        iss["suggestion"],
                    )
                    for iss in all_issues
                ],
            )
            conn.commit()

        return self.get_report(report_id)

    # =========================================================
    # UC-34, UC-35, UC-38: Retrieve Verification Reports
    # =========================================================
    def list_reports(self) -> list:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM verification_reports ORDER BY id DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_report(self, report_id: int) -> dict:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM verification_reports WHERE id = ?", (report_id,)
            ).fetchone()
            if not row:
                raise LookupError("Verification report not found.")

            issues = conn.execute(
                "SELECT * FROM verification_issues WHERE report_id = ? ORDER BY severity ASC, file_path ASC, line_number ASC",
                (report_id,),
            ).fetchall()

            proofs = conn.execute(
                "SELECT * FROM verification_proofs WHERE report_id = ? ORDER BY id DESC",
                (report_id,),
            ).fetchall()

        report = dict(row)
        report["issues"] = [dict(i) for i in issues]
        report["proofs"] = [
            {
                "id": p["id"],
                "report_id": p["report_id"],
                "file_name": p["file_name"],
                "file_type": p["file_type"],
                "file_size": p["file_size"],
                "uploaded_by": p["uploaded_by"],
                "notes": p["notes"],
                "uploaded_at": p["uploaded_at"],
            }
            for p in proofs
        ]
        return report

    # =========================================================
    # UC-36: Verifier Reviews and Submits Result
    # =========================================================
    def submit_verifier_review(
        self,
        report_id: int,
        decision: str,
        verifier_name: str,
        verifier_role: str,
        notes: str = "",
    ) -> dict:
        role_norm = (verifier_role or "").strip().lower()
        if role_norm not in ("verifier", "admin"):
            raise PermissionError(
                "Only users with the Verifier or Admin role can submit verification decisions."
            )

        allowed_decisions = {"Approved", "Conditional Approval", "Rejected"}
        if decision not in allowed_decisions:
            raise ValueError(
                f"Invalid verification decision. Choose from: {', '.join(sorted(allowed_decisions))}."
            )

        clean_name = (verifier_name or "Assigned Verifier").strip()
        clean_notes = (notes or "").strip()
        if decision == "Rejected" and not clean_notes:
            raise ValueError(
                "Please provide review remarks explaining why the build was rejected."
            )

        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        with self._get_conn() as conn:
            existing = conn.execute(
                "SELECT * FROM verification_reports WHERE id = ?", (report_id,)
            ).fetchone()
            if not existing:
                raise LookupError("Verification report not found.")

            conn.execute(
                """
                UPDATE verification_reports
                SET verifier_status = ?,
                    verifier_name = ?,
                    verifier_notes = ?,
                    reviewed_at = ?
                WHERE id = ?
                """,
                (decision, clean_name, clean_notes, now, report_id),
            )

            # Update linked generated_projects build status if present
            if existing["generated_project_id"]:
                new_build_status = (
                    "Verified"
                    if decision == "Approved"
                    else (
                        "Conditional"
                        if decision == "Conditional Approval"
                        else "Needs Revision"
                    )
                )
                conn.execute(
                    "UPDATE generated_projects SET status = ? WHERE id = ?",
                    (new_build_status, existing["generated_project_id"]),
                )
            conn.commit()

        return self.get_report(report_id)

    # =========================================================
    # UC-37: Upload Verification Proof
    # =========================================================
    def attach_verification_proof(
        self,
        report_id: int,
        uploaded_file,
        uploaded_by: str = "Verifier",
        verifier_role: str = "Verifier",
        notes: str = "",
    ) -> dict:
        role_norm = (verifier_role or "").strip().lower()
        if role_norm not in ("verifier", "admin"):
            raise PermissionError(
                "Only users with the Verifier or Admin role can upload verification proof."
            )

        if not uploaded_file or not uploaded_file.filename:
            raise ValueError("Please select a verification proof file to upload.")

        original_name = (
            secure_filename(uploaded_file.filename) or "verification_proof.txt"
        )
        ext = os.path.splitext(original_name)[1].lower()
        if ext not in self.ALLOWED_PROOF_EXTENSIONS:
            raise ValueError(
                f"Unsupported proof file type '{ext}'. Allowed: {', '.join(sorted(self.ALLOWED_PROOF_EXTENSIONS))}."
            )

        unique_stored_name = f"proof_{report_id}_{uuid.uuid4().hex[:8]}_{original_name}"
        full_path = os.path.join(self.proofs_dir, unique_stored_name)
        uploaded_file.save(full_path)
        file_size = os.path.getsize(full_path)

        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        with self._get_conn() as conn:
            existing = conn.execute(
                "SELECT id FROM verification_reports WHERE id = ?", (report_id,)
            ).fetchone()
            if not existing:
                if os.path.exists(full_path):
                    os.remove(full_path)
                raise LookupError("Verification report not found.")

            conn.execute(
                """
                INSERT INTO verification_proofs (
                    report_id, file_name, stored_path, file_type, file_size, uploaded_by, notes, uploaded_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_id,
                    original_name,
                    full_path,
                    ext.lstrip(".").upper() or "FILE",
                    file_size,
                    (uploaded_by or "Verifier").strip(),
                    (notes or "").strip(),
                    now,
                ),
            )
            conn.commit()

        return self.get_report(report_id)

    def get_proof_file(self, proof_id: int) -> tuple:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM verification_proofs WHERE id = ?", (proof_id,)
            ).fetchone()
            if not row:
                raise LookupError("Verification proof artifact not found.")

        stored_path = row["stored_path"]
        if not stored_path or not os.path.exists(stored_path):
            raise LookupError("Proof file is missing from server storage.")

        return stored_path, row["file_name"]
