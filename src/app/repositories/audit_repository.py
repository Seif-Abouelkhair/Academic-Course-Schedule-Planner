import json

from .base_repository import BaseRepository


class AuditRepository(BaseRepository):
    def record(self, admin_id, entity_type, entity_key, operation, before, after):
        cursor = self.db.cursor()
        try:
            cursor.execute(
                """INSERT INTO AcademicRuleAudit (admin_id, entity_type, entity_key,
                   operation, before_data, after_data) VALUES (%s,%s,%s,%s,%s,%s)""",
                (admin_id, entity_type, str(entity_key), operation,
                 json.dumps(before, default=str) if before is not None else None,
                 json.dumps(after, default=str) if after is not None else None),
            )
        finally:
            cursor.close()

    def recent(self, limit=100):
        return self.fetch_all(
            """SELECT a.audit_id, a.changed_at, a.entity_type, a.entity_key, a.operation,
               a.before_data, a.after_data, u.full_name AS administrator
               FROM AcademicRuleAudit a JOIN Administrators ad ON ad.admin_id=a.admin_id
               JOIN Users u ON u.user_id=ad.user_id
               ORDER BY a.changed_at DESC, a.audit_id DESC LIMIT %s""", (limit,)
        )
