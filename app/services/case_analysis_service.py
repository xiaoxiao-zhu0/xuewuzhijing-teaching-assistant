import os
from typing import Any, Dict, List

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from app.config import COURSEWARE_DIR
from app.services.courseware_store import load_manifest, update_manifest
from app.services.llm_service import llm_service


class CaseAnalysisService:
    def __init__(self):
        os.makedirs(COURSEWARE_DIR, exist_ok=True)

    def _fallback_structure(self, title: str, role: str, scenario: str, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        question_samples = [m.get("text", "") for m in messages if m.get("role") == "ai"][:4]
        return {
            "case_title": f"{title} - 教学案例分析",
            "role": role,
            "scenario": scenario or "常规课堂模拟",
            "teaching_objectives": [
                "完成核心概念讲解并确保学生能够复述关键定义",
                "通过互动提问识别不同层次学生的理解差异",
                "形成可复用的课堂应对与改进策略",
            ],
            "case_background": "基于AI辅助教学场景，围绕课堂互动表现与教学改进展开分析。",
            "learner_profile": [
                "学生A：基础较好，偏好原理追问",
                "学生B：中等基础，偏好例题与应用",
                "学生C：基础较弱，偏好结构化总结",
            ],
            "problem_description": question_samples or ["学生对抽象概念理解不足，课堂互动集中在概念澄清与应用迁移。"],
            "cause_analysis": [
                "概念讲解偏抽象，缺少具象化类比",
                "例题与练习数量不足，迁移路径不明确",
                "课堂总结颗粒度不够，记忆锚点不突出",
            ],
            "teaching_intervention_plan": [
                {"step": "导入", "action": "先用生活场景类比抽象概念", "expected_result": "降低理解门槛"},
                {"step": "讲解", "action": "增加分层例题并标注思路", "expected_result": "提升可迁移性"},
                {"step": "互动", "action": "按学生层次设计追问与反馈", "expected_result": "精准定位薄弱点"},
                {"step": "总结", "action": "提炼2-3条课堂记忆点", "expected_result": "巩固核心结论"},
            ],
            "interactive_process_record": [
                {"speaker": m.get("name", m.get("sender", "角色")), "content": m.get("text", "")}
                for m in messages[:10]
            ],
            "experiment_guidance": [
                "提供一项与课堂知识点对应的虚拟仿真实验任务",
                "要求学生提交实验截图、过程说明和结论反思",
                "将实验结果回流到下一轮课堂问答中进行复盘",
            ],
            "student_feedback_and_evidence": [
                "学生能复述核心概念并完成至少1道迁移题",
                "学生反馈中‘听懂但不会用’比例下降",
                "课堂互动问题从概念辨析转向应用讨论",
            ],
            "teaching_reflection_and_optimization": [
                "后续课件增加图示化流程图与关键术语高亮",
                "每个知识点配置‘定义-例题-变式-小结’固定结构",
                "引入角色化提问脚本，提升课堂互动节奏",
            ],
        }

    def _normalize_structure(self, payload: Dict[str, Any], fallback: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(fallback)
        for key, value in payload.items():
            if value not in (None, "", [], {}):
                out[key] = value
        return out

    def _build_structure(
        self,
        title: str,
        role: str,
        scenario: str,
        messages: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        fallback = self._fallback_structure(title, role, scenario, messages)
        prompt = f"""
请根据给定课堂模拟记录，输出“教学案例分析”的 JSON。只返回 JSON 对象，不要返回 markdown。

字段必须包含：
case_title
role
scenario
teaching_objectives (string[])
case_background (string)
learner_profile (string[])
problem_description (string[])
cause_analysis (string[])
teaching_intervention_plan (array: step/action/expected_result)
interactive_process_record (array: speaker/content)
experiment_guidance (string[])
student_feedback_and_evidence (string[])
teaching_reflection_and_optimization (string[])

课件标题：{title}
当前角色：{role}
模拟场景：{scenario}
课堂对话记录（节选）：{messages[:12]}
"""
        try:
            data = llm_service.generate_json(prompt)
            if isinstance(data, dict) and data:
                return self._normalize_structure(data, fallback)
        except Exception:
            pass
        return fallback

    def _write_list(self, doc: Document, heading: str, items: List[str]) -> None:
        doc.add_heading(heading, level=1)
        if not items:
            doc.add_paragraph("暂无")
            return
        for item in items:
            doc.add_paragraph(str(item), style="List Bullet")

    def _write_table(self, doc: Document, heading: str, rows: List[Dict[str, Any]], cols: List[str], labels: List[str]) -> None:
        doc.add_heading(heading, level=1)
        table = doc.add_table(rows=1, cols=len(cols))
        table.style = "Table Grid"
        head = table.rows[0].cells
        for i, label in enumerate(labels):
            head[i].text = label
        for row in rows or []:
            cells = table.add_row().cells
            for i, key in enumerate(cols):
                cells[i].text = str(row.get(key, ""))

    def _write_docx(self, output_path: str, structure: Dict[str, Any]) -> None:
        doc = Document()
        title = doc.add_heading(structure.get("case_title", "教学案例分析"), level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if title.runs:
            title.runs[0].font.size = Pt(20)

        meta = doc.add_paragraph()
        meta.add_run("角色：").bold = True
        meta.add_run(str(structure.get("role", "")))
        meta.add_run("    场景：").bold = True
        meta.add_run(str(structure.get("scenario", "")))

        doc.add_heading("案例背景", level=1)
        doc.add_paragraph(str(structure.get("case_background", "暂无")))
        self._write_list(doc, "教学目标", structure.get("teaching_objectives", []))
        self._write_list(doc, "学习者画像", structure.get("learner_profile", []))
        self._write_list(doc, "问题描述", structure.get("problem_description", []))
        self._write_list(doc, "成因分析", structure.get("cause_analysis", []))
        self._write_table(
            doc,
            "教学干预方案",
            structure.get("teaching_intervention_plan", []),
            ["step", "action", "expected_result"],
            ["环节", "干预动作", "预期结果"],
        )
        self._write_table(
            doc,
            "互动过程记录",
            structure.get("interactive_process_record", []),
            ["speaker", "content"],
            ["角色", "发言内容"],
        )
        self._write_list(doc, "学生动手实验指导", structure.get("experiment_guidance", []))
        self._write_list(doc, "学生反馈与证据", structure.get("student_feedback_and_evidence", []))
        self._write_list(doc, "教学反思与优化", structure.get("teaching_reflection_and_optimization", []))
        doc.save(output_path)

    def generate_case_analysis(self, courseware_id: str, role: str = "teacher", scenario: str = "") -> Dict[str, Any]:
        manifest = load_manifest(courseware_id)
        title = manifest.get("title", courseware_id)
        simulate_payload = manifest.get("simulate_class", {}) or {}
        messages = simulate_payload.get("messages", []) if isinstance(simulate_payload, dict) else []

        structure = self._build_structure(title, role, scenario, messages)
        output_path = os.path.join(COURSEWARE_DIR, f"{courseware_id}_case_analysis.docx")
        self._write_docx(output_path, structure)

        update_manifest(
            courseware_id,
            case_analysis=structure,
            artifacts={"case_analysis": output_path},
        )

        return {
            "code": 0,
            "data": {
                "courseware_id": courseware_id,
                "file_path": output_path,
                "structure": structure,
            },
        }


case_analysis_service = CaseAnalysisService()
