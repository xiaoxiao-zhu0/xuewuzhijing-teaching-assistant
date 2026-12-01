"""Small, portable preparation projects; separate from timetable courses."""
from datetime import datetime
import hashlib
import json
import uuid
from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import update
from app.database import SessionLocal
from app.models.knowledge import Knowledge
from app.models.lesson_project import LessonProject
from app.security import request_username
from app.services.courseware_store import ensure_courseware_access

router = APIRouter()


class ProjectData(BaseModel):
    topic: str = Field(min_length=1, max_length=120)
    target_audience: str = Field(default='', max_length=120)
    course_duration: str = Field(default='', max_length=60)
    teaching_objectives: list[str] = Field(default_factory=list, max_length=20)
    knowledge_ids: list[int] | None = Field(default=None, max_length=100)
    current_courseware_id: str | None = Field(default=None, max_length=180)
    status: Literal['draft', 'reviewed', 'archived'] = 'draft'
    expected_revision: int = Field(default=0, ge=0)


def _sources(db, username, ids):
    if ids is None:
        return None
    rows = db.query(Knowledge).filter(Knowledge.username == username, Knowledge.id.in_(ids)).all()
    if len(rows) != len(set(ids)):
        raise HTTPException(404, '选中的资料不存在或无权访问')
    return [{'id': row.id, 'filename': row.title,
             'content_hash': hashlib.sha256((row.content or '').encode()).hexdigest()} for row in rows]


def _payload(db, username, data):
    if not data.topic.strip() or any(len(v) > 1000 for v in data.teaching_objectives):
        raise HTTPException(422, '请填写主题，并将每个教学目标控制在 1000 字以内')
    if data.current_courseware_id:
        ensure_courseware_access(data.current_courseware_id, username)
    result = data.model_dump(exclude={'expected_revision'})
    result['source_versions'] = _sources(db, username, data.knowledge_ids)
    return json.dumps(result, ensure_ascii=False)


def _serialize(db, row):
    payload = json.loads(row.payload)
    ids = payload.get('knowledge_ids')
    changed = False
    if ids is not None:
        try:
            current = _sources(db, row.username, ids)
            changed = sorted((s['id'], s['content_hash']) for s in current) != sorted((s['id'], s['content_hash']) for s in payload.get('source_versions', []))
        except HTTPException:
            changed = True
    artifact_missing = False
    if payload.get('current_courseware_id'):
        try:
            ensure_courseware_access(payload['current_courseware_id'], row.username)
        except HTTPException:
            artifact_missing = True
            payload['current_courseware_id'] = None
    return {**payload, 'id': row.id, 'revision': row.revision, 'artifact_missing': artifact_missing,
            'updated_at': row.updated_at.isoformat(), 'sources_changed': changed}


@router.get('/projects')
def list_projects(request: Request):
    with SessionLocal() as db:
        rows = db.query(LessonProject).filter_by(username=request_username(request)).order_by(LessonProject.updated_at.desc()).limit(100).all()
        return {'code': 0, 'data': [_serialize(db, row) for row in rows]}


@router.post('/projects')
def create_project(data: ProjectData, request: Request):
    username = request_username(request)
    with SessionLocal() as db:
        row = LessonProject(id=uuid.uuid4().hex, username=username, payload=_payload(db, username, data))
        db.add(row); db.commit(); db.refresh(row)
        return {'code': 0, 'data': _serialize(db, row)}


@router.get('/projects/{project_id}')
def get_project(project_id: str, request: Request):
    with SessionLocal() as db:
        row = db.query(LessonProject).filter_by(id=project_id, username=request_username(request)).first()
        if row is None:
            raise HTTPException(404, '备课任务不存在')
        return {'code': 0, 'data': _serialize(db, row)}


@router.delete('/projects/{project_id}')
def delete_project(project_id: str, request: Request):
    with SessionLocal() as db:
        row = db.query(LessonProject).filter_by(id=project_id, username=request_username(request)).first()
        if row is None:
            raise HTTPException(404, '备课任务不存在')
        db.delete(row); db.commit()
        return {'code': 0, 'message': '已删除备课记录；课件、资料和导出副本需分别处理'}


@router.put('/projects/{project_id}')
def save_project(project_id: str, data: ProjectData, request: Request):
    username = request_username(request)
    with SessionLocal() as db:
        row = db.query(LessonProject).filter_by(id=project_id, username=username).first()
        if row is None:
            raise HTTPException(404, '备课任务不存在')
        payload = _payload(db, username, data)
        result = db.execute(update(LessonProject).where(LessonProject.id == project_id,
            LessonProject.username == username, LessonProject.revision == data.expected_revision)
            .values(payload=payload, revision=data.expected_revision + 1, updated_at=datetime.utcnow()))
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(409, '备课任务已更新，请刷新后重试')
        db.commit(); db.expire_all()
        return {'code': 0, 'data': _serialize(db, db.get(LessonProject, project_id))}
