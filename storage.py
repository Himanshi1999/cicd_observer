import aiosqlite
import json
from datetime import datetime
from models import PipelineEvent, TriageResult, FailureCategory, Severity

DB_PATH = "cicd_observer.db"

class Storage:
    def __init__(self):
        self.db_path = DB_PATH

    async def connect(self):
        async with aiosqlite.connect(self.db_path) as db:
            await self._create_tables(db)
        print("Storage ready")

    async def _create_tables(self, db):
        # Table 1 — every pipeline event we receive
        await db.execute("""
            CREATE TABLE IF NOT EXISTS pipeline_events (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                pipeline_id  TEXT NOT NULL,
                repo_name    TEXT NOT NULL,
                branch       TEXT NOT NULL,
                stage        TEXT NOT NULL,
                status       TEXT NOT NULL,
                logs         TEXT NOT NULL,
                triggered_by TEXT NOT NULL,
                timestamp    TEXT NOT NULL
            )
        """)

        # Table 2 — triage result for each failed event
        await db.execute("""
            CREATE TABLE IF NOT EXISTS triage_results (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                pipeline_id    TEXT NOT NULL,
                category       TEXT NOT NULL,
                severity       TEXT NOT NULL,
                root_cause     TEXT NOT NULL,
                suggested_fix  TEXT NOT NULL,
                confidence     REAL NOT NULL,
                triage_time_ms REAL NOT NULL,
                created_at     TEXT NOT NULL
            )
        """)

        # Index for fast lookup by pipeline_id
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_pipeline_id
            ON triage_results(pipeline_id)
        """)

        await db.commit()

    async def save_event(self, event: PipelineEvent):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO pipeline_events
                (pipeline_id, repo_name, branch, stage, status, logs, triggered_by, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                event.pipeline_id,
                event.repo_name,
                event.branch,
                event.stage.value,
                event.status.value,
                event.logs,
                event.triggered_by,
                event.timestamp.isoformat()
            ))
            await db.commit()

    async def save_triage(self, result: TriageResult):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO triage_results
                (pipeline_id, category, severity, root_cause,
                 suggested_fix, confidence, triage_time_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                result.pipeline_id,
                result.category.value,
                result.severity.value,
                result.root_cause,
                result.suggested_fix,
                result.confidence,
                result.triage_time_ms,
                datetime.now().isoformat()
            ))
            await db.commit()

    async def get_recent_failures(self, limit: int = 20) -> list[dict]:
        """Get recent failures with their triage results joined"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("""
                SELECT
                    e.pipeline_id,
                    e.repo_name,
                    e.branch,
                    e.stage,
                    e.triggered_by,
                    e.timestamp,
                    t.category,
                    t.severity,
                    t.root_cause,
                    t.suggested_fix,
                    t.confidence,
                    t.triage_time_ms
                FROM pipeline_events e
                LEFT JOIN triage_results t
                    ON e.pipeline_id = t.pipeline_id
                WHERE e.status = 'failed'
                ORDER BY e.timestamp DESC
                LIMIT ?
            """, (limit,))
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_stats(self) -> dict:
        """Summary stats — useful for the dashboard"""
        async with aiosqlite.connect(self.db_path) as db:
            # Total failures
            cursor = await db.execute(
                "SELECT COUNT(*) FROM pipeline_events WHERE status = 'failed'"
            )
            total_failures = (await cursor.fetchone())[0]

            # Failures by category
            cursor = await db.execute("""
                SELECT category, COUNT(*) as count
                FROM triage_results
                GROUP BY category
                ORDER BY count DESC
            """)
            by_category = {row[0]: row[1] for row in await cursor.fetchall()}

            # Average triage time
            cursor = await db.execute(
                "SELECT AVG(triage_time_ms) FROM triage_results"
            )
            avg_triage_ms = (await cursor.fetchone())[0] or 0

            # Failures by repo
            cursor = await db.execute("""
                SELECT repo_name, COUNT(*) as count
                FROM pipeline_events
                WHERE status = 'failed'
                GROUP BY repo_name
                ORDER BY count DESC
            """)
            by_repo = {row[0]: row[1] for row in await cursor.fetchall()}

        return {
            "total_failures":   total_failures,
            "by_category":      by_category,
            "avg_triage_ms":    round(avg_triage_ms, 2),
            "by_repo":          by_repo
        }

storage = Storage()