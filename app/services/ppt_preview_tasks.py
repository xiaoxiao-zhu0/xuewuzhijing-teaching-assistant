"""Bounded, single-process background conversion for PPT previews."""
from concurrent.futures import ThreadPoolExecutor
import logging
from threading import Lock
from urllib.parse import quote

from fastapi import HTTPException

from app.services.ppt_preview_service import ppt_preview_service
from app.services.task_service import task_service


TASK_TYPE = 'ppt_preview'
MAX_ACTIVE_PREVIEWS = 4
logger = logging.getLogger(__name__)


def preview_result(courseware_id, image_names):
    base = f'/api/ppt/preview_image/{quote(courseware_id, safe="")}'
    return {'courseware_id': courseware_id, 'images': [f'{base}/{name}' for name in image_names]}


class PPTPreviewTasks:
    def __init__(self):
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='ppt-preview')
        self._active = {}
        self._lock = Lock()

    def submit(self, courseware_id, username, revision, force):
        key = username, courseware_id, revision
        with self._lock:
            if key in self._active:
                return self._active[key]
            if len(self._active) >= MAX_ACTIVE_PREVIEWS:
                raise HTTPException(503, '预览任务较多，请稍后重试')
            task_id = task_service.create_task(TASK_TYPE, {
                'courseware_id': courseware_id, 'revision': revision,
            }, username=username)
            if not task_id:
                raise HTTPException(503, '预览任务创建失败，请重试')
            self._active[key] = task_id
            try:
                self._worker.submit(self._run, task_id, key, force)
            except RuntimeError:
                del self._active[key]
                task_service.update_task(task_id, 'failed', {'message': '预览任务未能启动，请重试'})
                raise HTTPException(503, '预览任务未能启动，请重试') from None
            return task_id

    def _run(self, task_id, key, force):
        _, courseware_id, revision = key
        status, result = 'failed', {'message': '预览任务未完成，请重试'}
        try:
            if task_service.update_task(task_id, 'running'):
                data = ppt_preview_service.export_preview_images(
                    courseware_id, force=force, expected_revision=revision)
                status, result = 'completed', preview_result(courseware_id, data['image_names'])
        except (FileNotFoundError, HTTPException) as exc:
            result = {'message': exc.detail if isinstance(exc, HTTPException) else str(exc)}
        except Exception as exc:
            logger.warning('PPT preview failed (%s): %s', task_id, type(exc).__name__)
            result = {'message': '图片转换失败，请检查 PowerPoint 或 LibreOffice 后重试'}
        finally:
            with self._lock:
                task_service.update_task(task_id, status, result)
                del self._active[key]


ppt_preview_tasks = PPTPreviewTasks()
