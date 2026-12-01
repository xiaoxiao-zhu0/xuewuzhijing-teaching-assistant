import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.config import COURSEWARE_MANIFEST_DIR
from app.database import SessionLocal
from app.models.dialogue import Dialogue, DialogueMessage


class DialogueService:
    def _load_courseware_links(self, username: str) -> Dict[str, List[Dict[str, Any]]]:
        links: Dict[str, List[Dict[str, Any]]] = {}
        if not os.path.isdir(COURSEWARE_MANIFEST_DIR):
            return links

        for file_name in os.listdir(COURSEWARE_MANIFEST_DIR):
            if not file_name.endswith(".json"):
                continue
            path = os.path.join(COURSEWARE_MANIFEST_DIR, file_name)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    manifest = json.load(f)
            except Exception:
                continue

            generation_meta = manifest.get("generation_meta", {}) or {}
            if generation_meta.get("username") != username:
                continue
            session_id = str(generation_meta.get("session_id", "") or "").strip()
            if not session_id:
                continue

            artifacts = manifest.get("artifacts", {}) or {}
            links.setdefault(session_id, []).append(
                {
                    "courseware_id": manifest.get("courseware_id") or os.path.splitext(file_name)[0],
                    "title": manifest.get("title") or os.path.splitext(file_name)[0],
                    "updated_at": manifest.get("updated_at"),
                    "has_ppt": bool(artifacts.get("ppt")),
                    "has_lesson_plan": bool(artifacts.get("lesson_plan")),
                    "has_simulate_class": bool(manifest.get("simulate_class")),
                }
            )

        for session_id, items in links.items():
            items.sort(key=lambda item: item.get("updated_at") or "", reverse=True)
        return links

    def get_dialogues(self, username: str) -> List[Dict[str, Any]]:
        db = SessionLocal()
        try:
            courseware_links = self._load_courseware_links(username)
            dialogues = (
                db.query(Dialogue)
                .filter(Dialogue.username == username)
                .order_by(Dialogue.updated_at.desc(), Dialogue.id.desc())
                .all()
            )
            return [
                {
                    "id": d.id,
                    "session_id": d.session_id,
                    "title": d.title or "",
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                    "message_count": len(d.messages),
                    "has_courseware": bool(courseware_links.get(d.session_id)),
                    "coursewares": courseware_links.get(d.session_id, []),
                }
                for d in dialogues
            ]
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Get dialogues error: %s", type(e).__name__)

            return []
        finally:
            db.close()

    def get_dialogue_detail(self, dialogue_id: int, username: str) -> Dict[str, Any]:
        db = SessionLocal()
        try:
            courseware_links = self._load_courseware_links(username)
            dialogue = db.query(Dialogue).filter(Dialogue.id == dialogue_id, Dialogue.username == username).first()
            if dialogue:
                msgs = sorted(dialogue.messages, key=lambda m: (m.created_at or m.id))
                messages = [
                    {
                        "id": msg.id,
                        "role": msg.role,
                        "content": msg.content,
                        "created_at": msg.created_at.isoformat() if msg.created_at else None,
                    }
                    for msg in msgs
                ]
                return {
                    "id": dialogue.id,
                    "session_id": dialogue.session_id,
                    "title": dialogue.title or "",
                    "messages": messages,
                    "created_at": dialogue.created_at.isoformat() if dialogue.created_at else None,
                    "coursewares": courseware_links.get(dialogue.session_id, []),
                }
            return None
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Get dialogue detail error: %s", type(e).__name__)

            return None
        finally:
            db.close()

    def sync_dialogue(self, session_id: str, messages: List[Dict[str, Any]], title: Optional[str] = None, username: str = "guest") -> Dict[str, Any]:
        username = (username or "guest").strip() or "guest"
        if not session_id:
            session_id = "session-" + __import__("uuid").uuid4().hex
        db = SessionLocal()
        try:
            dialogue = db.query(Dialogue).filter(Dialogue.session_id == session_id, Dialogue.username == username).first()
            if dialogue is None:
                dialogue = Dialogue(
                    username=username,
                    session_id=session_id,
                    title=title or "",
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
                db.add(dialogue)
                db.flush()
            else:
                if title:
                    dialogue.title = title
                dialogue.updated_at = datetime.utcnow()

            db.query(DialogueMessage).filter(DialogueMessage.dialogue_id == dialogue.id).delete()
            for message in messages:
                db.add(
                    DialogueMessage(
                        dialogue_id=dialogue.id,
                        role=str(message.get("role", "user")),
                        content=str(message.get("content", "")),
                        created_at=datetime.utcnow(),
                    )
                )

            db.commit()
            return {"id": dialogue.id, "session_id": session_id}
        except Exception as e:
            db.rollback()
            __import__("logging").getLogger(__name__).warning("Sync dialogue error: %s", type(e).__name__)

            raise RuntimeError("对话未能保存，请检查本机存储后重试") from None
        finally:
            db.close()

    def delete_dialogue(self, dialogue_id: int, username: str) -> bool:
        db = SessionLocal()
        try:
            dialogue = db.query(Dialogue).filter(Dialogue.id == dialogue_id, Dialogue.username == username).first()
            if dialogue:
                db.delete(dialogue)
                db.commit()
                return True
            return False
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Delete dialogue error: %s", type(e).__name__)

            db.rollback()
            return False
        finally:
            db.close()


dialogue_service = DialogueService()
