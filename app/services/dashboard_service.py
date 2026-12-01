import json
from pathlib import Path
from app.config import COURSEWARE_MANIFEST_DIR
from app.database import SessionLocal
from app.models.course import Course
from app.models.dialogue import Dialogue
from app.models.knowledge import Knowledge
from app.services.courseware_store import manifest_owner


class DashboardService:
    def get_stats(self, username):
        with SessionLocal() as db:
            stats = {"courses": db.query(Course).filter_by(username=username).count(),
                     "dialogues": db.query(Dialogue).filter_by(username=username).count(),
                     "knowledge": db.query(Knowledge).filter_by(username=username).count(),
                     "lesson_plans": 0}
        for path in Path(COURSEWARE_MANIFEST_DIR).glob('*.json'):
            try:
                manifest = json.loads(path.read_text(encoding='utf-8'))
            except (ValueError, OSError):
                continue
            if manifest_owner(manifest) == username and manifest.get('artifacts', {}).get('lesson_plan'):
                stats['lesson_plans'] += 1
        return stats


dashboard_service = DashboardService()
