from fastapi import HTTPException
from app.storage import atomic_json, storage_lock
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from app.config import TASKS_DIR


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

class TaskService:
    def __init__(self):
        self.tasks_dir = TASKS_DIR
        os.makedirs(self.tasks_dir, exist_ok=True)
    
    def create_task(self, task_type: str, params: Dict[str, Any], *, username: str) -> str:
        """
        创建异步任务
        """
        try:
            task_id = str(uuid.uuid4())
            task_id = str(uuid.UUID(task_id))
            task_file = os.path.join(self.tasks_dir, f"{task_id}.json")
            now = _utc_now_iso()
            task_data = {
                "task_id": task_id,
                "username": username,
                "type": task_type,
                "params": params,
                "status": "pending",
                "result": None,
                "created_at": now,
                "updated_at": now,
            }
            atomic_json(task_file, task_data)
            return task_id
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Create task error: %s", type(e).__name__)

            return None
    
    def get_task(self, task_id: str) -> Dict[str, Any]:
        """
        获取任务状态
        """
        try:
            task_id = str(uuid.UUID(task_id))
            task_file = os.path.join(self.tasks_dir, f"{task_id}.json")
            if os.path.exists(task_file):
                with open(task_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            return None
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Get task error: %s", type(e).__name__)

            return None
    
    def update_task(self, task_id: str, status: str, result: Any = None) -> bool:
        with storage_lock:
            return self._update_task(task_id, status, result)

    def fail_interrupted_tasks(self, task_type: str) -> None:
        for path in Path(self.tasks_dir).glob('*.json'):
            task = self.get_task(path.stem)
            if task and task.get('type') == task_type and task.get('status') in {'pending', 'running'}:
                self.update_task(path.stem, 'failed', {'message': '服务已重启，请重新提交任务'})

    def _update_task(self, task_id: str, status: str, result: Any = None) -> bool:
        """
        更新任务状态
        """
        try:
            task_id = str(uuid.UUID(task_id))
            task_file = os.path.join(self.tasks_dir, f"{task_id}.json")
            if os.path.exists(task_file):
                with open(task_file, 'r', encoding='utf-8') as f:
                    task_data = json.load(f)
                task_data["status"] = status
                task_data["result"] = result
                task_data["updated_at"] = _utc_now_iso()
                atomic_json(task_file, task_data)
                return True
            return False
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Update task error: %s", type(e).__name__)

            return False

# 全局任务管理服务实例
task_service = TaskService()
