import os
import uuid
import hashlib
import zipfile
import re
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException
from app.config import (UPLOAD_DIR, MAX_UPLOAD_BYTES, MAX_DOCUMENT_CHARS,
                        MAX_ARCHIVE_BYTES, MAX_ARCHIVE_ENTRIES, MAX_USER_STORAGE_BYTES)
from app.storage import contained_path, storage_lock

MAX_TEXT_CHARS = MAX_DOCUMENT_CHARS
ALLOWED_EXTENSIONS = {'.txt', '.md', '.csv', '.docx', '.pptx', '.doc', '.ppt', '.pdf',
                      '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.mp4', '.mov', '.avi', '.mkv', '.webm', '.html'}


def safe_filename(name: str) -> str:
    base = re.split(r"[/\\]", name or "upload")[-1].replace("..", "_")
    base = re.sub(r'[<>:"|?*\x00-\x1f]', '_', base)
    return base[:200] if base else "upload"


def _safe_scope(scope: str) -> str:
    if not scope:
        raise HTTPException(401, "缺少文件归属")
    return hashlib.sha256(scope.encode()).hexdigest()[:32]


def validate_upload(filename: str, data: bytes) -> None:
    if not data:
        raise HTTPException(400, "空文件")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "文件超过本地演示的大小限制")
    ext = Path(safe_filename(filename)).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "不支持此文件类型")
    if ext in {'.docx', '.pptx'}:
        import io
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > MAX_ARCHIVE_ENTRIES or sum(v.file_size for v in entries) > MAX_ARCHIVE_BYTES:
                    raise HTTPException(413, "文档解压后过大")
                required = 'word/document.xml' if ext == '.docx' else 'ppt/presentation.xml'
                if required not in archive.namelist():
                    raise HTTPException(415, "文档内容与扩展名不符")
        except zipfile.BadZipFile:
            raise HTTPException(415, "文档格式损坏或扩展名不符") from None
    if ext == '.pdf' and not data.lstrip().startswith(b'%PDF-'):
        raise HTTPException(415, "PDF 内容与扩展名不符")


def save_upload_bytes(filename: str, data: bytes, scope: str, category: str = "chat") -> str:
    with storage_lock:
        return _save_upload_bytes(filename, data, scope, category)


def _save_upload_bytes(filename: str, data: bytes, scope: str, category: str) -> str:
    validate_upload(filename, data)
    from app.services.storage_budget import assert_storage_available
    assert_storage_available(scope, len(data))
    if category not in {'chat', 'knowledge'}:
        raise ValueError("Invalid upload category")
    user_upload_dir = str(contained_path(UPLOAD_DIR, category, _safe_scope(scope)))
    os.makedirs(user_upload_dir, exist_ok=True)
    used = sum(p.stat().st_size for folder in ('chat', 'knowledge')
               for p in contained_path(UPLOAD_DIR, folder, _safe_scope(scope)).glob('*') if p.is_file())
    if used + len(data) > MAX_USER_STORAGE_BYTES:
        raise HTTPException(413, "已达到本机个人文件配额，请先清理资料")
    unique = f"{uuid.uuid4().hex[:10]}_{safe_filename(filename)}"
    path = os.path.join(user_upload_dir, unique)
    with open(path, "wb") as f:
        f.write(data)
    return path


def _truncate(text: str) -> str:
    text = (text or "").strip()
    if len(text) > MAX_TEXT_CHARS:
        raise HTTPException(413, "文档正文超过解析上限，请拆分后上传")
    return text


def extract_text_from_file(file_path: str) -> Tuple[str, str]:
    ext = Path(file_path).suffix.lower()
    hint = ""

    try:
        if ext in (".txt", ".md", ".csv"):
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        elif ext == ".docx":
            from docx import Document

            doc = Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            tables = ['\n'.join(' | '.join(cell.text for cell in row.cells) for row in table.rows) for table in doc.tables]
            text = '\n\n'.join(paragraphs + tables)
        elif ext == ".pptx":
            from pptx import Presentation

            prs = Presentation(file_path)
            parts = []
            for slide_index, slide in enumerate(prs.slides, 1):
                parts.append(f"[第 {slide_index} 张幻灯片]")
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text:
                        parts.append(shape.text.strip())
                    if getattr(shape, 'has_table', False):
                        parts.extend(' | '.join(cell.text for cell in row.cells) for row in shape.table.rows)
            text = "\n".join(parts)
        elif ext == ".ppt":
            return "", "旧版 .ppt 请先另存为 .pptx 再上传，或改用 Word/PDF。"
        elif ext == ".doc":
            return "", "旧版 .doc 请先另存为 .docx 再上传，或改用 PDF。"
        elif ext == ".pdf":
            import PyPDF2

            text_parts = []
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                if len(reader.pages) > 500:
                    raise HTTPException(413, "PDF 页数超过 500 页，请拆分后上传")
                for page_number, page in enumerate(reader.pages, 1):
                    page_text = page.extract_text() or ""
                    if page_text.strip():
                        text_parts.append(f"[第 {page_number} 页]\n{page_text}")
            text = "\n".join(text_parts)
        elif ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"):
            text = ""
            hint = "图片已保存；当前版本未启用 OCR，可将图片作为排版或案例参考，并用文字补充说明。"
        elif ext in (".mp4", ".mov", ".avi", ".mkv", ".webm"):
            import cv2

            cap = cv2.VideoCapture(file_path)
            if not cap.isOpened():
                return "", "视频已保存，但暂时无法读取视频内容。"
            fps = cap.get(cv2.CAP_PROP_FPS) or 0
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            duration = round(frame_count / fps, 2) if fps > 0 else 0
            sample_points = []
            if frame_count > 0:
                for ratio in (0.1, 0.5, 0.9):
                    index = min(frame_count - 1, max(0, int(frame_count * ratio)))
                    sample_points.append(round(index / fps, 2) if fps > 0 else index)
            cap.release()
            text = (
                f"视频资料概览：时长 {duration} 秒，分辨率 {width}x{height}，"
                f"帧率 {round(fps, 2) if fps else 0}fps，采样时间点 {sample_points}。"
            )
            hint = "当前版本已提取视频元数据，可用于教学设计参考；如需更强的视频摘要，可继续接入语音转写与关键帧描述。"
        else:
            text = ""
            hint = f"暂不支持的格式 {ext}，文件已保存，可下载后手动参考。"
    except HTTPException:
        raise
    except Exception:
        text = ""
        hint = "解析失败，请检查文件是否损坏或已加密，或另存为受支持的格式。"

    text = _truncate(text)
    if not text and not hint:
        hint = "未提取到可用文本内容，可直接在对话中说明需求。"
    return text, hint
