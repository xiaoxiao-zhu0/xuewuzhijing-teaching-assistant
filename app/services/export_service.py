import os
import zipfile
from typing import Any, Dict, List

from app.config import COURSEWARE_DIR
from app.services.courseware_store import load_manifest
from app.storage import resolve_storage_path


class ExportService:
    def __init__(self):
        pass

    def _collect_files(self, courseware_id: str) -> List[str]:
        manifest = load_manifest(courseware_id)
        files: List[str] = []

        def append_if_exists(path: str):
            if isinstance(path, str) and path:
                resolved = resolve_storage_path(path, COURSEWARE_DIR)
                if resolved.is_file():
                    files.append(str(resolved))

        for path in manifest.get("artifacts", {}).values():
            if isinstance(path, list):
                for item in path:
                    append_if_exists(item)
            else:
                append_if_exists(path)

        for item in manifest.get("interactive_content", []) or []:
            if isinstance(item, dict):
                append_if_exists(item.get("filepath", ""))

        if files:
            # 去重并保持顺序
            return list(dict.fromkeys(files))

        for ext in (".pptx", ".docx", ".html", ".gif", ".mp4"):
            path = os.path.join(COURSEWARE_DIR, f"{courseware_id}{ext}")
            append_if_exists(path)
        return list(dict.fromkeys(files))

    def export_courseware(self, courseware_id: str) -> Dict[str, Any]:
        try:
            files = self._collect_files(courseware_id)
            if not files:
                return {"code": 404, "message": "未找到可导出的课件文件"}

            zip_path = os.path.join(COURSEWARE_DIR, f"{courseware_id}.zip")
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                for path in files:
                    zipf.write(path, arcname=os.path.basename(path))

            return {
                "code": 0,
                "data": {
                    "file_path": zip_path,
                    "files": files,
                },
            }
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Export courseware error: %s", type(e).__name__)

            return {"code": 500, "message": "导出课件失败"}


export_service = ExportService()
