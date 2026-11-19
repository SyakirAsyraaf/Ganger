# ganger-backend/modules/reporter.py
import csv
import html
import io
import json
import os
import sqlite3
from datetime import datetime


class MigrationReporter:
    """
    Handles Module 7: Reporting and Dashboard
    - UC-39 View Conversion Dashboard
    - UC-40 View Migration Report
    - UC-41 Filter Migration Report
    - UC-42 Export Migration Report (CSV, JSON, Printable HTML)
    - UC-43 View Migration History
    - UC-44 View Evaluation Score
    - UC-45 View Migration Summary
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
                CREATE TABLE IF NOT EXISTS migration_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_name TEXT NOT NULL,
                    scope TEXT NOT NULL DEFAULT 'all',
                    total_files INTEGER NOT NULL DEFAULT 0,
                    xml_count INTEGER NOT NULL DEFAULT 0,
                    kotlin_count INTEGER NOT NULL DEFAULT 0,
                    backend_count INTEGER NOT NULL DEFAULT 0,
                    total_loc INTEGER NOT NULL DEFAULT 0,
                    evaluation_score INTEGER NOT NULL DEFAULT 92,
                    syntax_score INTEGER NOT NULL DEFAULT 95,
                    static_score INTEGER NOT NULL DEFAULT 90,
                    mapping_coverage INTEGER NOT NULL DEFAULT 94,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    warning_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'Completed',
                    verifier_status TEXT NOT NULL DEFAULT 'Pending Review',
                    initiated_by TEXT NOT NULL DEFAULT 'Developer',
                    details_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _safe_scalar(self, conn, query: str, params: tuple = (), default=0):
        try:
            row = conn.execute(query, params).fetchone()
            if row and row[0] is not None:
                return row[0]
        except sqlite3.OperationalError:
            return default
        return default

    def _safe_rows(self, conn, query: str, params: tuple = ()) -> list:
        try:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        except sqlite3.OperationalError:
            return []

    # =========================================================
    # LOG & SYNC MIGRATION REPORT DATA
    # =========================================================
    def log_migration(
        self,
        project_name: str,
        total_files: int,
        xml_count: int = 0,
        kotlin_count: int = 0,
        backend_count: int = 0,
        scope: str = "all",
        total_loc: int = 0,
        evaluation_score: int = None,
        syntax_score: int = None,
        static_score: int = None,
        mapping_coverage: int = None,
        status: str = "Completed",
        verifier_status: str = "Pending Review",
        initiated_by: str = "Developer",
        details: dict = None,
    ) -> dict:
        clean_name = (project_name or "MigratedProject").strip()
        total_f = int(total_files or 0)
        xml_c = int(xml_count or 0)
        kt_c = int(kotlin_count or 0)
        be_c = int(backend_count or 0)
        loc_c = int(total_loc or max(total_f * 42, 0))

        syn = int(syntax_score) if syntax_score is not None else 96
        sta = int(static_score) if static_score is not None else 91
        cov = (
            int(mapping_coverage)
            if mapping_coverage is not None
            else (min(100, round(((xml_c + kt_c + be_c) / max(total_f, 1)) * 100)) if total_f else 90)
        )
        eval_score = (
            int(evaluation_score)
            if evaluation_score is not None
            else round((syn * 0.4) + (sta * 0.35) + (cov * 0.25))
        )

        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        with self._get_conn() as conn:
            cursor = conn.execute(
                """
                INSERT INTO migration_reports (
                    project_name, scope, total_files, xml_count, kotlin_count,
                    backend_count, total_loc, evaluation_score, syntax_score,
                    static_score, mapping_coverage, status, verifier_status,
                    initiated_by, details_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_name,
                    (scope or "all").lower(),
                    total_f,
                    xml_c,
                    kt_c,
                    be_c,
                    loc_c,
                    eval_score,
                    syn,
                    sta,
                    cov,
                    status,
                    verifier_status,
                    initiated_by,
                    json.dumps(details or {}),
                    now,
                ),
            )
            rep_id = cursor.lastrowid
            conn.commit()

        return self.get_report(rep_id)

    def sync_verification_result(
        self,
        app_name: str,
        overall_score: int,
        syntax_score: int,
        static_score: int,
        error_count: int,
        warning_count: int,
        automated_status: str,
        verifier_status: str = "Pending Review",
    ):
        """Updates the latest matching migration report when Module 6 verification runs or is reviewed."""
        clean = (app_name or "").strip()
        if not clean:
            return
        with self._get_conn() as conn:
            row = conn.execute(
                """
                SELECT id, mapping_coverage FROM migration_reports
                WHERE LOWER(project_name) = LOWER(?)
                   OR LOWER(project_name) LIKE LOWER(?)
                ORDER BY id DESC LIMIT 1
                """,
                (clean, f"%{clean}%"),
            ).fetchone()

            if row:
                cov = row["mapping_coverage"] or 94
                blended_eval = round((int(overall_score) * 0.75) + (int(cov) * 0.25))
                final_status = (
                    verifier_status
                    if verifier_status and verifier_status != "Pending Review"
                    else automated_status
                )
                conn.execute(
                    """
                    UPDATE migration_reports
                    SET evaluation_score = ?,
                        syntax_score = ?,
                        static_score = ?,
                        error_count = ?,
                        warning_count = ?,
                        status = ?,
                        verifier_status = ?
                    WHERE id = ?
                    """,
                    (
                        blended_eval,
                        int(syntax_score),
                        int(static_score),
                        int(error_count),
                        int(warning_count),
                        final_status,
                        verifier_status,
                        row["id"],
                    ),
                )
                conn.commit()

    # =========================================================
    # UC-40 & UC-41: VIEW & FILTER MIGRATION REPORTS
    # =========================================================
    def list_reports(
        self,
        search: str = "",
        status: str = "",
        scope: str = "",
        min_score=None,
        date_from: str = "",
        date_to: str = "",
    ) -> list:
        clauses = ["1=1"]
        params = []

        if search and search.strip():
            clauses.append("(LOWER(project_name) LIKE ? OR LOWER(initiated_by) LIKE ?)")
            term = f"%{search.strip().lower()}%"
            params.extend([term, term])

        if status and status.strip() and status.upper() != "ALL":
            st = status.strip().lower()
            clauses.append("(LOWER(status) = ? OR LOWER(verifier_status) = ?)")
            params.extend([st, st])

        if scope and scope.strip() and scope.upper() != "ALL":
            clauses.append("LOWER(scope) = ?")
            params.append(scope.strip().lower())

        if min_score is not None and str(min_score).strip() != "":
            try:
                clauses.append("evaluation_score >= ?")
                params.append(int(min_score))
            except ValueError:
                pass

        if date_from and date_from.strip():
            clauses.append("substr(created_at, 1, 10) >= ?")
            params.append(date_from.strip())

        if date_to and date_to.strip():
            clauses.append("substr(created_at, 1, 10) <= ?")
            params.append(date_to.strip())

        where_sql = " AND ".join(clauses)
        with self._get_conn() as conn:
            rows = conn.execute(
                f"SELECT * FROM migration_reports WHERE {where_sql} ORDER BY id DESC",
                tuple(params),
            ).fetchall()

        results = []
        for r in rows:
            item = dict(r)
            try:
                item["details"] = json.loads(item.pop("details_json", "{}") or "{}")
            except Exception:
                item["details"] = {}
            results.append(item)
        return results

    def get_report(self, report_id: int) -> dict:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM migration_reports WHERE id = ?", (report_id,)).fetchone()
            if not row:
                raise LookupError("Migration report not found.")
        item = dict(row)
        try:
            item["details"] = json.loads(item.pop("details_json", "{}") or "{}")
        except Exception:
            item["details"] = {}
        return item

    # =========================================================
    # UC-44 & UC-45: EVALUATION SCORE & MIGRATION SUMMARY
    # =========================================================
    def compute_summary_and_scores(self, reports: list) -> dict:
        count = len(reports)
        if count == 0:
            return {
                "total_migrations": 0,
                "total_files_converted": 0,
                "total_swift_loc": 0,
                "layer_breakdown": {
                    "ui_layouts": 0,
                    "business_logic": 0,
                    "backend_data": 0,
                    "config_other": 0,
                },
                "evaluation_scores": {
                    "overall_average": 0,
                    "syntax_average": 0,
                    "static_average": 0,
                    "mapping_coverage_average": 0,
                },
                "verification_breakdown": {
                    "approved": 0,
                    "passed": 0,
                    "pending_review": 0,
                    "rejected_or_failed": 0,
                },
                "total_errors": 0,
                "total_warnings": 0,
            }

        total_files = sum(int(r.get("total_files", 0)) for r in reports)
        total_loc = sum(int(r.get("total_loc", 0)) for r in reports)
        ui_count = sum(int(r.get("xml_count", 0)) for r in reports)
        logic_count = sum(int(r.get("kotlin_count", 0)) for r in reports)
        backend_count = sum(int(r.get("backend_count", 0)) for r in reports)
        config_count = max(0, total_files - (ui_count + logic_count + backend_count))

        avg_eval = round(sum(int(r.get("evaluation_score", 0)) for r in reports) / count)
        avg_syn = round(sum(int(r.get("syntax_score", 0)) for r in reports) / count)
        avg_sta = round(sum(int(r.get("static_score", 0)) for r in reports) / count)
        avg_cov = round(sum(int(r.get("mapping_coverage", 0)) for r in reports) / count)

        approved = sum(1 for r in reports if (r.get("verifier_status") or "").lower() in ("approved", "conditional approval"))
        passed = sum(1 for r in reports if "pass" in (r.get("status") or "").lower() or (r.get("status") or "").lower() == "completed")
        pending = sum(1 for r in reports if (r.get("verifier_status") or "").lower() == "pending review")
        failed = sum(1 for r in reports if (r.get("status") or "").lower() == "failed" or (r.get("verifier_status") or "").lower() == "rejected")

        return {
            "total_migrations": count,
            "total_files_converted": total_files,
            "total_swift_loc": total_loc,
            "layer_breakdown": {
                "ui_layouts": ui_count,
                "business_logic": logic_count,
                "backend_data": backend_count,
                "config_other": config_count,
            },
            "evaluation_scores": {
                "overall_average": avg_eval,
                "syntax_average": avg_syn,
                "static_average": avg_sta,
                "mapping_coverage_average": avg_cov,
            },
            "verification_breakdown": {
                "approved": approved,
                "passed": passed,
                "pending_review": pending,
                "rejected_or_failed": failed,
            },
            "total_errors": sum(int(r.get("error_count", 0)) for r in reports),
            "total_warnings": sum(int(r.get("warning_count", 0)) for r in reports),
        }

    # =========================================================
    # UC-43: VIEW MIGRATION HISTORY
    # =========================================================
    def get_migration_history(self, limit: int = 30) -> list:
        events = []
        with self._get_conn() as conn:
            rep_rows = self._safe_rows(
                conn,
                "SELECT id, project_name, scope, total_files, evaluation_score, status, verifier_status, initiated_by, created_at FROM migration_reports ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            for r in rep_rows:
                events.append(
                    {
                        "event_id": f"mig-{r['id']}",
                        "report_id": r["id"],
                        "event_type": "Migration Run",
                        "project_name": r["project_name"],
                        "scope": r["scope"],
                        "files_count": r["total_files"],
                        "evaluation_score": r["evaluation_score"],
                        "status": r["verifier_status"] if r["verifier_status"] != "Pending Review" else r["status"],
                        "actor": r["initiated_by"] or "Developer",
                        "timestamp": r["created_at"],
                    }
                )

            build_rows = self._safe_rows(
                conn,
                "SELECT id, app_name, bundle_id, ios_target, revision, total_files, status, created_at FROM generated_projects ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            for b in build_rows:
                events.append(
                    {
                        "event_id": f"build-{b['id']}",
                        "build_id": b["id"],
                        "event_type": f"Xcode Build v{b['revision']}",
                        "project_name": b["app_name"],
                        "scope": f"iOS {b['ios_target']}+",
                        "files_count": b["total_files"],
                        "evaluation_score": None,
                        "status": b["status"],
                        "actor": "SwiftGenerator",
                        "timestamp": b["created_at"],
                    }
                )

            ver_rows = self._safe_rows(
                conn,
                "SELECT id, app_name, revision, overall_score, automated_status, verifier_status, verifier_name, created_at FROM verification_reports ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            for v in ver_rows:
                events.append(
                    {
                        "event_id": f"ver-{v['id']}",
                        "verification_id": v["id"],
                        "event_type": "Code Verification",
                        "project_name": f"{v['app_name']} (v{v['revision']})",
                        "scope": "Syntax & Static",
                        "files_count": None,
                        "evaluation_score": v["overall_score"],
                        "status": v["verifier_status"] if v["verifier_status"] != "Pending Review" else v["automated_status"],
                        "actor": v["verifier_name"] or "CodeVerifier",
                        "timestamp": v["created_at"],
                    }
                )

        events.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
        return events[:limit]

    # =========================================================
    # UC-39: VIEW CONVERSION DASHBOARD (USER & ADMIN)
    # =========================================================
    def get_dashboard_metrics(self, is_admin: bool = False) -> dict:
        reports = self.list_reports()
        summary = self.compute_summary_and_scores(reports)
        history = self.get_migration_history(limit=12)

        with self._get_conn() as conn:
            imported_projects = self._safe_scalar(conn, "SELECT COUNT(*) FROM projects", default=0)
            generated_builds = self._safe_scalar(conn, "SELECT COUNT(*) FROM generated_projects", default=0)
            verification_runs = self._safe_scalar(conn, "SELECT COUNT(*) FROM verification_reports", default=0)
            recent_projects = self._safe_rows(
                conn,
                "SELECT id, name, source_type, total_files, created_at FROM projects ORDER BY id DESC LIMIT 5",
            )

            admin_stats = {}
            if is_admin:
                total_users = self._safe_scalar(conn, "SELECT COUNT(*) FROM users", default=0)
                active_users = self._safe_scalar(
                    conn, "SELECT COUNT(*) FROM users WHERE LOWER(status) = 'active'", default=0
                )
                verifiers_count = self._safe_scalar(
                    conn, "SELECT COUNT(*) FROM users WHERE LOWER(role) = 'verifier'", default=0
                )
                pending_reviews = self._safe_scalar(
                    conn,
                    "SELECT COUNT(*) FROM verification_reports WHERE verifier_status = 'Pending Review'",
                    default=0,
                )
                admin_stats = {
                    "total_users": total_users,
                    "active_users": active_users,
                    "verifiers_count": verifiers_count,
                    "pending_reviews": pending_reviews,
                }

        return {
            "role_view": "admin" if is_admin else "user",
            "kpis": {
                "imported_projects": imported_projects,
                "completed_migrations": summary["total_migrations"],
                "generated_ios_builds": generated_builds,
                "verification_runs": verification_runs,
                "average_evaluation_score": summary["evaluation_scores"]["overall_average"],
                "total_files_converted": summary["total_files_converted"],
                "total_swift_loc": summary["total_swift_loc"],
            },
            "admin_stats": admin_stats,
            "summary": summary,
            "recent_reports": reports[:6],
            "recent_projects": recent_projects,
            "history": history,
        }

    # =========================================================
    # UC-42: EXPORT MIGRATION REPORT (CSV / JSON / HTML)
    # =========================================================
    def export_reports(self, fmt: str = "csv", report_id=None, filters: dict = None) -> tuple:
        fmt_clean = (fmt or "csv").strip().lower()
        filters = filters or {}

        if report_id:
            reports = [self.get_report(int(report_id))]
            base_filename = f"Ganger_Migration_Report_{report_id}"
        else:
            reports = self.list_reports(
                search=filters.get("search", ""),
                status=filters.get("status", ""),
                scope=filters.get("scope", ""),
                min_score=filters.get("min_score"),
                date_from=filters.get("date_from", ""),
                date_to=filters.get("date_to", ""),
            )
            stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            base_filename = f"Ganger_Migration_Reports_{stamp}"

        summary = self.compute_summary_and_scores(reports)

        if fmt_clean == "json":
            payload = {
                "exported_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "summary": summary,
                "reports": reports,
            }
            content_bytes = json.dumps(payload, indent=2).encode("utf-8")
            return content_bytes, "application/json", f"{base_filename}.json"

        if fmt_clean == "html":
            rows_html = "\n".join(
                f"""
                <tr>
                    <td>#{r['id']}</td>
                    <td><strong>{html.escape(str(r['project_name']))}</strong></td>
                    <td>{html.escape(str(r['scope']).upper())}</td>
                    <td>{r['total_files']} ({r['xml_count']} UI / {r['kotlin_count']} Logic / {r['backend_count']} Data)</td>
                    <td>{r['total_loc']}</td>
                    <td><strong>{r['evaluation_score']}%</strong></td>
                    <td>{html.escape(str(r['status']))}</td>
                    <td>{html.escape(str(r['verifier_status']))}</td>
                    <td>{html.escape(str(r['created_at']))}</td>
                </tr>
                """
                for r in reports
            )
            doc_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>{base_filename}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #111827; padding: 32px; }}
  h1 {{ font-size: 22px; margin-bottom: 4px; }}
  .sub {{ color: #6B7280; font-size: 13px; margin-bottom: 24px; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 24px; }}
  .card {{ border: 1px solid #E5E7EB; border-radius: 8px; padding: 12px 14px; background: #F9FAFB; }}
  .card .lbl {{ font-size: 11px; color: #6B7280; text-transform: uppercase; }}
  .card .val {{ font-size: 20px; font-weight: 700; margin-top: 4px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ border: 1px solid #E5E7EB; padding: 8px 10px; text-align: left; }}
  th {{ background: #F3F4F6; font-weight: 600; }}
</style>
</head>
<body>
  <h1>Ganger — Android-to-iOS Migration Report</h1>
  <div class="sub">Generated on {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')} · Total Records: {len(reports)}</div>
  <div class="grid">
    <div class="card"><div class="lbl">Migrations</div><div class="val">{summary['total_migrations']}</div></div>
    <div class="card"><div class="lbl">Files Converted</div><div class="val">{summary['total_files_converted']}</div></div>
    <div class="card"><div class="lbl">Avg Evaluation Score</div><div class="val">{summary['evaluation_scores']['overall_average']}%</div></div>
    <div class="card"><div class="lbl">Generated Swift LOC</div><div class="val">{summary['total_swift_loc']}</div></div>
  </div>
  <table>
    <thead>
      <tr>
        <th>ID</th>
        <th>Project</th>
        <th>Scope</th>
        <th>Files Breakdown</th>
        <th>Swift LOC</th>
        <th>Eval Score</th>
        <th>Pipeline Status</th>
        <th>Verifier Sign-Off</th>
        <th>Created At</th>
      </tr>
    </thead>
    <tbody>
      {rows_html if rows_html else '<tr><td colspan="9">No migration records matched the selected filters.</td></tr>'}
    </tbody>
  </table>
</body>
</html>"""
            return doc_html.encode("utf-8"), "text/html", f"{base_filename}.html"

        # Default: CSV export
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "Report ID",
                "Project Name",
                "Scope",
                "Total Files",
                "UI Layout Files",
                "Business Logic Files",
                "Backend/Data Files",
                "Total Swift LOC",
                "Evaluation Score (%)",
                "Syntax Score (%)",
                "Static Analysis Score (%)",
                "Mapping Coverage (%)",
                "Errors",
                "Warnings",
                "Status",
                "Verifier Status",
                "Initiated By",
                "Created At",
            ]
        )
        for r in reports:
            writer.writerow(
                [
                    r.get("id"),
                    r.get("project_name"),
                    r.get("scope"),
                    r.get("total_files"),
                    r.get("xml_count"),
                    r.get("kotlin_count"),
                    r.get("backend_count"),
                    r.get("total_loc"),
                    r.get("evaluation_score"),
                    r.get("syntax_score"),
                    r.get("static_score"),
                    r.get("mapping_coverage"),
                    r.get("error_count"),
                    r.get("warning_count"),
                    r.get("status"),
                    r.get("verifier_status"),
                    r.get("initiated_by"),
                    r.get("created_at"),
                ]
            )

        return output.getvalue().encode("utf-8"), "text/csv", f"{base_filename}.csv"