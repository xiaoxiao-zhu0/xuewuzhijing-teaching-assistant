import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Dict, List

from fastapi import HTTPException
from app.config import COURSEWARE_DIR, COURSEWARE_PREVIEW_DIR
from app.services.courseware_store import load_manifest, manifest_owner, update_manifest
from app.storage import resolve_storage_path, contained_path, storage_lock


class PPTPreviewService:
    def __init__(self):
        self._export_lock = Lock()

    def _preview_dir(self, courseware_id: str) -> Path:
        return contained_path(COURSEWARE_PREVIEW_DIR, courseware_id)

    def _ppt_path(self, courseware_id: str, manifest: dict) -> Path:
        artifacts = manifest.get("artifacts", {}) or {}
        ppt_path = artifacts.get("ppt") or os.path.join(COURSEWARE_DIR, f"{courseware_id}.pptx")
        return resolve_storage_path(ppt_path, COURSEWARE_DIR)

    def _existing_images(self, courseware_id: str, manifest: dict) -> list[str]:
        if manifest.get('preview_revision', 0) != manifest.get('edit_revision', 0):
            return []
        preview_dir = self._preview_dir(courseware_id)
        names = manifest.get('preview_images') or []
        return names if all(contained_path(preview_dir, name).is_file() for name in names) else []

    def preview_state(self, courseware_id: str, manifest: dict) -> tuple[int, list[str]]:
        if not self._ppt_path(courseware_id, manifest).is_file():
            raise FileNotFoundError("未找到 PPT 文件")
        return manifest.get('edit_revision', 0), self._existing_images(courseware_id, manifest)

    def _export_with_powerpoint(self, ppt_path: Path, temp_dir: Path) -> None:
        script = f"""
$ErrorActionPreference = 'Stop'
$pptPath = '{str(ppt_path).replace(chr(39), chr(39) * 2)}'
$outDir = '{str(temp_dir).replace(chr(39), chr(39) * 2)}'
$powerPoint = $null
$presentation = $null
try {{
  $powerPoint = New-Object -ComObject PowerPoint.Application
  $powerPoint.DisplayAlerts = 1
  $presentation = $powerPoint.Presentations.Open($pptPath, $false, $false, $false)
  $presentation.Export($outDir, 'PNG', 1280, 720)
}} finally {{
  if ($presentation -ne $null) {{ $presentation.Close() }}
  if ($powerPoint -ne $null) {{ $powerPoint.Quit() }}
}}
"""
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "PowerPoint 预览导出失败")

    def _export_with_libreoffice(self, ppt_path: Path, temp_dir: Path) -> None:
        office_cmd = shutil.which("soffice") or shutil.which("libreoffice")
        if not office_cmd and os.name == 'nt':
            office_path = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'LibreOffice/program/soffice.exe'
            if office_path.is_file():
                office_cmd = str(office_path)
        pdftoppm_cmd = shutil.which("pdftoppm")
        if not office_cmd or not pdftoppm_cmd:
            raise RuntimeError("服务器缺少 LibreOffice 或 poppler-utils，无法导出 PPT 图片预览")

        pdf_result = subprocess.run(
            [office_cmd, f"-env:UserInstallation={(temp_dir / 'office-profile').as_uri()}",
             "--headless", "--convert-to", "pdf", "--outdir", str(temp_dir), str(ppt_path)],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if pdf_result.returncode != 0:
            raise RuntimeError(pdf_result.stderr.strip() or pdf_result.stdout.strip() or "PPT 转 PDF 失败")

        pdf_path = temp_dir / f"{ppt_path.stem}.pdf"
        if not pdf_path.exists():
            pdf_candidates = list(temp_dir.glob("*.pdf"))
            if not pdf_candidates:
                raise RuntimeError("PPT 转 PDF 后未找到输出文件")
            pdf_path = pdf_candidates[0]

        png_prefix = temp_dir / "slide"
        png_result = subprocess.run(
            [pdftoppm_cmd, "-png", "-r", "144", str(pdf_path), str(png_prefix)],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if png_result.returncode != 0:
            raise RuntimeError(png_result.stderr.strip() or png_result.stdout.strip() or "PDF 转图片失败")

    def _export_raw_images(self, ppt_path: Path, temp_dir: Path) -> None:
        errors: List[str] = []
        if os.name == "nt":
            try:
                self._export_with_powerpoint(ppt_path, temp_dir)
                return
            except Exception as exc:
                errors.append(str(exc))
        try:
            self._export_with_libreoffice(ppt_path, temp_dir)
            return
        except Exception as exc:
            errors.append(str(exc))
        raise RuntimeError("；".join(error for error in errors if error) or "PPT 预览导出失败")

    def export_preview_images(self, courseware_id: str, force: bool = False, *,
                              expected_revision: int) -> Dict[str, List[str]]:
        with self._export_lock:
            with storage_lock:
                manifest = load_manifest(courseware_id)
                self._check_revision(manifest, expected_revision)
                revision, existing = self.preview_state(courseware_id, manifest)
                if existing and not force:
                    return {"image_names": existing}
                ppt_path = self._ppt_path(courseware_id, manifest)

            with TemporaryDirectory(prefix='ppt-preview-', dir=COURSEWARE_PREVIEW_DIR) as temporary:
                temp_dir = Path(temporary)
                self._export_raw_images(ppt_path, temp_dir)
                images = sorted(
                    (path for path in temp_dir.iterdir() if path.is_file() and path.suffix.lower() == '.png'),
                    key=lambda path: [int(part) if part.isdigit() else part.casefold()
                                      for part in re.split(r'(\d+)', path.name)],
                )
                if not images:
                    raise RuntimeError("PPT 预览导出后未生成图片")
                with storage_lock:
                    self._check_revision(load_manifest(courseware_id), revision)
                    preview_dir = self._preview_dir(courseware_id)
                    preview_dir.mkdir(parents=True, exist_ok=True)
                    names = []
                    try:
                        for index, path in enumerate(images, 1):
                            name = f'{temp_dir.name}_slide_{index:03d}.png'
                            path.replace(preview_dir / name)
                            names.append(name)
                        update_manifest(courseware_id, preview_images=names, preview_revision=revision)
                    except Exception:
                        for name in names:
                            (preview_dir / name).unlink(missing_ok=True)
                        raise
                    for old in preview_dir.glob('*.png'):
                        if old.name not in names:
                            try:
                                old.unlink()
                            except OSError:
                                pass
                return {"image_names": names}

    @staticmethod
    def _check_revision(manifest: dict, revision: int) -> None:
        if (not manifest_owner(manifest) or manifest.get('deletion_pending')
                or manifest.get('edit_revision', 0) != revision):
            raise HTTPException(409, '课件已更新或删除，请重新打开预览')


ppt_preview_service = PPTPreviewService()
