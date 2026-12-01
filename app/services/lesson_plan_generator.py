import os
import uuid
from typing import Any, Dict, List, Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from app.config import COURSEWARE_DIR
from app.services.courseware_store import load_manifest, update_manifest
from app.services.llm_service import llm_service


class LessonPlanGenerator:
    def __init__(self):
        os.makedirs(COURSEWARE_DIR, exist_ok=True)

    def _fallback_structure(self, instruction: str, content: str) -> Dict[str, Any]:
        topic = (instruction or "教学教案").strip()[:40] or "教学教案"
        excerpt = (content or instruction or "").strip()
        excerpt = excerpt[:240] if excerpt else "围绕核心知识点展开讲解。"
        return {
            "title": topic,
            "teaching_objectives": ["理解核心概念", "掌握关键知识点", "能够完成课堂练习"],
            "key_points": ["核心概念", "典型案例"],
            "difficulties": ["抽象概念理解", "迁移应用"],
            "teaching_methods": ["讲授法", "案例分析", "互动问答"],
            "teaching_process": [
                {"step": "导入", "duration": "5分钟", "content": "通过问题、案例或情境导入课程主题。"},
                {"step": "新授", "duration": "25分钟", "content": excerpt},
                {"step": "课堂互动", "duration": "10分钟", "content": "围绕重点知识设计提问、讨论或练习。"},
                {"step": "总结", "duration": "5分钟", "content": "回顾本节重点难点并布置课后任务。"},
            ],
            "classroom_activities": ["课堂提问", "分组讨论"],
            "homework": ["整理知识框架", "完成课后练习"],
            "evaluation": ["课堂参与度", "作业完成质量"],
        }

    def _normalize_structure(self, data: Dict[str, Any], fallback_instruction: str, fallback_content: str) -> Dict[str, Any]:
        fallback = self._fallback_structure(fallback_instruction, fallback_content)
        out = dict(fallback)
        for key in out:
            if key in data and data.get(key) not in (None, ""):
                out[key] = data[key]
        if not isinstance(out.get("teaching_process"), list):
            out["teaching_process"] = fallback["teaching_process"]
        return out

    def _build_structure(self, instruction: str, content: str, lesson_plan_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if isinstance(lesson_plan_data, dict) and lesson_plan_data:
            return self._normalize_structure(lesson_plan_data, instruction, content)

        prompt = f"""
请根据以下教学需求生成结构化教案 JSON。
只返回 JSON 对象，不要返回 markdown 或解释。

字段：
title
teaching_objectives
key_points
difficulties
teaching_methods
teaching_process: 数组，每项包含 step duration content
classroom_activities
homework
evaluation

教学需求：{instruction}
补充内容：{content}
"""
        try:
            data = llm_service.generate_json(prompt)
            if isinstance(data, dict) and data:
                return self._normalize_structure(data, instruction, content)
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Build lesson plan structure error: %s", type(e).__name__)

        return self._fallback_structure(instruction, content)

    def _write_list_section(self, doc: Document, heading: str, items: List[str]) -> None:
        doc.add_heading(heading, level=1)
        if not items:
            doc.add_paragraph("暂无")
            return
        for item in items:
            doc.add_paragraph(str(item), style="List Bullet")

    def _write_process_section(self, doc: Document, items: List[Dict[str, Any]]) -> None:
        doc.add_heading("教学过程", level=1)
        if not items:
            doc.add_paragraph("暂无")
            return
        table = doc.add_table(rows=1, cols=3)
        table.style = "Table Grid"
        cells = table.rows[0].cells
        cells[0].text = "环节"
        cells[1].text = "时长"
        cells[2].text = "内容"
        for item in items:
            row = table.add_row().cells
            row[0].text = str(item.get("step", ""))
            row[1].text = str(item.get("duration", ""))
            row[2].text = str(item.get("content", ""))

    def _create_docx(self, output_path: str, structure: Dict[str, Any]) -> None:
        doc = Document()
        title = doc.add_heading(structure.get("title", "教学教案"), level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if title.runs:
            title.runs[0].font.size = Pt(20)

        self._write_list_section(doc, "教学目标", structure.get("teaching_objectives", []))
        self._write_list_section(doc, "教学重点", structure.get("key_points", []))
        self._write_list_section(doc, "教学难点", structure.get("difficulties", []))
        self._write_list_section(doc, "教学方法", structure.get("teaching_methods", []))
        self._write_process_section(doc, structure.get("teaching_process", []))
        self._write_list_section(doc, "课堂活动设计", structure.get("classroom_activities", []))
        self._write_list_section(doc, "课后作业", structure.get("homework", []))
        self._write_list_section(doc, "评价方式", structure.get("evaluation", []))
        doc.save(output_path)

    def generate_lesson_plan(
        self,
        instruction: str,
        content: str,
        courseware_id: Optional[str] = None,
        title: Optional[str] = None,
        lesson_plan_data: Optional[Dict[str, Any]] = None,
        generation_meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        try:
            courseware_id = courseware_id or str(uuid.uuid4())
            structure = self._build_structure(instruction, content, lesson_plan_data)
            generation_meta = dict(generation_meta or {})
            if not generation_meta.get('is_template', True) and structure != lesson_plan_data:
                generation_meta.update(is_template=True, generation_status='mixed_template',
                    fallback_reason='教案含教学模板补充，请核对各环节')
            if title:
                structure["title"] = title

            lesson_plan_path = os.path.join(COURSEWARE_DIR, f"{courseware_id}.docx")
            self._create_docx(lesson_plan_path, structure)

            update_manifest(
                courseware_id,
                title=structure.get("title"),
                lesson_plan=structure,
                generation_meta=generation_meta or {},
                artifacts={"lesson_plan": lesson_plan_path},
            )

            return {
                "code": 0,
                "data": {
                    "courseware_id": courseware_id,
                    "file_path": lesson_plan_path,
                    "structure": structure,
                },
            }
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Generate lesson plan error: %s", type(e).__name__)

            return {"code": 500, "message": "生成教案失败"}

    def revise_lesson_plan(self, courseware_id: str, feedback: str) -> Dict[str, Any]:
        from app.config import LLM_MODE
        if LLM_MODE == 'offline':
            return {'code': 422, 'message': '离线模式不自动改写教案，请导出后编辑，或连接本机模型后重试'}
        manifest = load_manifest(courseware_id)
        current_plan = manifest.get("lesson_plan", {}) or {}
        base_title = manifest.get("title", courseware_id)
        prompt = f"""
请根据当前教案和修改意见，返回新的完整教案 JSON。
只返回 JSON。

当前教案：{current_plan}
修改意见：{feedback}
"""
        try:
            data = llm_service.generate_json(prompt)
            if not isinstance(data, dict) or not data.get('teaching_process'):
                raise ValueError('Invalid lesson plan response')
        except Exception:
            return {'code': 503, 'message': '模型未完成教案修改，原有教案已保留'}
        structure = self._normalize_structure(data or current_plan, base_title, feedback)
        return self.generate_lesson_plan(
            instruction=base_title,
            content=feedback,
            courseware_id=courseware_id,
            title=structure.get("title", base_title),
            lesson_plan_data=structure,
            generation_meta=manifest.get("generation_meta", {}),
        )


lesson_plan_generator = LessonPlanGenerator()
