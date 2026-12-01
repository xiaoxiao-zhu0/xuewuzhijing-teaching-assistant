"""Intent extractor for teaching requirements."""

from datetime import datetime
import os
import re
from typing import Any, Dict, List

from app.services.llm_service import llm_service
from app.config import LLM_MODE

LOG_FILE = os.path.join(os.path.dirname(__file__), "intent_extractor.log")


def log_message(message: str):
    # Full prompts and model output are intentionally not written to disk.
    return None


class IntentExtractor:
    def __init__(self):
        log_message("Intent Extractor initialized")

    def _default_result(self, text: str) -> Dict[str, Any]:
        raw_text = (text or "").strip()
        quoted = re.search(r"《([^》]{2,32})》", raw_text)
        topic = quoted.group(1).strip() if quoted else raw_text[:50]
        bad_tokens = ("基于以下教学要素", "基于以下对话", "用户最终需求", "{", "}", "json")
        if any(token in topic.lower() for token in bad_tokens):
            topic = "未命名课程"
        return {
            "teaching_objectives": [],
            "knowledge_points": [],
            "logical_order": [],
            "key_difficulties": {"key": [], "difficulties": []},
            "style_preference": "",
            "target_audience": "",
            "topic": topic,
            "course_duration": "",
            "reference_preferences": [],
            "coach_questions": [],
            "information_status": "partial",
        }

    def _normalize_result(self, result: Dict[str, Any], text: str) -> Dict[str, Any]:
        normalized = self._default_result(text)
        if not isinstance(result, dict):
            return normalized

        for key in normalized.keys():
            if key in result and result[key] not in (None, ""):
                normalized[key] = result[key]

        if not isinstance(normalized.get("teaching_objectives"), list):
            normalized["teaching_objectives"] = []
        if not isinstance(normalized.get("knowledge_points"), list):
            normalized["knowledge_points"] = []
        if not isinstance(normalized.get("logical_order"), list):
            normalized["logical_order"] = []
        if not isinstance(normalized.get("reference_preferences"), list):
            normalized["reference_preferences"] = []
        if not isinstance(normalized.get("coach_questions"), list):
            normalized["coach_questions"] = []
        if not isinstance(normalized.get("key_difficulties"), dict):
            normalized["key_difficulties"] = {"key": [], "difficulties": []}
        normalized["key_difficulties"].setdefault("key", [])
        normalized["key_difficulties"].setdefault("difficulties", [])
        if any(token in str(normalized.get("topic", "")).lower() for token in ("基于以下教学要素", "基于以下对话", "{", "}", "json")):
            normalized["topic"] = self._default_result(text)["topic"]
        return normalized

    def extract_teaching_elements(self, text: str) -> Dict[str, Any]:
        if LLM_MODE == 'offline':
            result = self._default_result(text)
            topics = ['冒泡排序', '进程与线程', '进程和线程', '死锁', '二叉树', '图的遍历', '计算机网络', '人工智能', 'AI 通识', '排序算法']
            matched = next((topic for topic in topics if topic in text), None)
            if matched:
                result['topic'] = matched
                result['knowledge_points'] = [matched + '的基本概念', matched + '的典型应用']
            else:
                result['topic'] = re.sub(r'^(?:user:|请|帮我|生成|设计|制作|一节|一份|关于|基于)+', '', result['topic']).strip()[:32]
            duration = re.search(r'(\d+)\s*分钟', text)
            result['course_duration'] = duration.group(0) if duration else ''
            result['target_audience'] = next((name for name in ['大学生', '高中生', '初中生', '小学生'] if name in text), '')
            result['coach_questions'] = [question for value, question in [(result['target_audience'], '这节课面向什么学生？'), (result['course_duration'], '课程时长是多少？')] if not value]
            result['generation_mode'] = 'offline_template'
            return result
        log_message(f"Extracting teaching elements from: {text[:100]}...")

        prompt = f"""
你是教学需求分析助手。请从下面文本中提取结构化教学信息，并只返回 JSON 对象。

返回字段必须包含：
teaching_objectives: string[]
knowledge_points: string[]
logical_order: string[]
key_difficulties: {{ "key": string[], "difficulties": string[] }}
style_preference: string
target_audience: string
topic: string
course_duration: string
reference_preferences: string[]
coach_questions: string[]
information_status: "complete" | "partial"

要求：
1. 如果信息不完整，请生成 1 到 4 个高质量追问，放到 coach_questions。
2. coach_questions 要聚焦缺失信息，比如授课对象、时长、风格、重点难点、参考资料。
3. 不要输出任何 JSON 以外的内容。

待分析文本：
{text}
"""

        try:
            log_message("Calling LLM service...")
            result = llm_service.generate_json(prompt)
            log_message(f"LLM result type: {type(result)}")
            normalized = self._normalize_result(result, text)
            log_message(f"Extracted topic: {normalized.get('topic', 'Untitled')}")
            log_message(f"Coach questions: {len(normalized.get('coach_questions', []))}")
            return normalized
        except Exception as exc:
            log_message(f"Extract teaching elements error: {exc}")
            return self._default_result(text)

    def extract_from_conversation(self, conversation_history: List[Dict[str, str]]) -> Dict[str, Any]:
        log_message(f"Extracting from conversation history with {len(conversation_history)} messages")
        user_messages = [msg for msg in conversation_history if msg.get("role") == "user"]
        conversation_text = "\n".join(
            f"user: {msg.get('content', '')}" for msg in (user_messages or conversation_history)
        )
        log_message(f"Conversation text length: {len(conversation_text)}")
        return self.extract_teaching_elements(conversation_text)


intent_extractor = IntentExtractor()
