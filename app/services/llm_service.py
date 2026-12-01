import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List
from urllib import error as urllib_error
from urllib import request as urllib_request

from app.config import (
    QWEN_API_KEY, QWEN_MODEL,
    FALLBACK_API_KEY, FALLBACK_BASE_URL, FALLBACK_CHAT_MODEL,
    LLM_MODE, LOCAL_LLM_BASE_URL, LOCAL_LLM_MODEL, MODEL_TIMEOUT_SECONDS, LOCAL_MODEL_TIMEOUT_SECONDS, ALLOW_EXTERNAL_FALLBACK
)
from app.config import API_PROFILE, FREE_API_PROVIDER, FREE_API_MODEL, FREE_API_KEY, FREE_API_TIMEOUT_SECONDS
import httpx
from contextvars import ContextVar
from app.services.local_model import validate_local_endpoint, validate_local_model
from app.services.free_api import FreeAPIError, FreeAPISettings, provider_error

_request_error = ContextVar('model_request_error', default='')

LOG_FILE = os.path.join(os.path.dirname(__file__), "llm_service.log")

# 通义千问 OpenAI 兼容接口 URL
QWEN_OPENAI_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"


def log_message(message: str):
    # Full prompts and model output are intentionally not written to disk.
    return None


def _normalize_messages(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    normalized: List[Dict[str, str]] = []
    for item in messages:
        role = item.get("role", "user")
        if role not in {"system", "user", "assistant"}:
            role = "user"
        content = "" if item.get("content") is None else str(item.get("content", ""))
        content = _sanitize_text(content)
        if content:
            normalized.append({"role": role, "content": content})
    return normalized


def _sanitize_text(text: str) -> str:
    """清理模型输入/输出中的控制字符、替换符和常见乱码片段。"""
    if text is None:
        return ""
    cleaned = str(text).replace("\ufeff", "").replace("\ufffd", "")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _strip_markdown_fences(text: str) -> str:
    cleaned = _sanitize_text(text)
    fence_match = re.match(r"^```(?:json|markdown|md|text)?\s*(.*?)\s*```$", cleaned, flags=re.S | re.I)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


class LLMService:
    @property
    def _last_error(self):
        return _request_error.get()

    @_last_error.setter
    def _last_error(self, value):
        _request_error.set(value)

    def __init__(self) -> None:
        self._last_error = ""
        log_message("LLM service initialized")

    def _set_error(self, message: str) -> None:
        self._last_error = message
        log_message(message)

    def get_last_error(self) -> str:
        return self._last_error

    def _extract_openai_text(self, data: Dict[str, Any]) -> str:
        """从 OpenAI 兼容格式响应中提取文本"""
        choices = data.get("choices", [])
        if not isinstance(choices, list) or not choices:
            return ""

        first_choice = choices[0] if isinstance(choices[0], dict) else {}
        message = first_choice.get("message", {}) if isinstance(first_choice, dict) else {}
        content = message.get("content")

        if isinstance(content, str):
            return content.strip()

        return ""

    def _qwen_request_openai(self, messages: List[Dict[str, str]], max_tokens: int = 1024) -> Dict[str, Any]:
        """使用 OpenAI 兼容接口调用通义千问"""
        payload = {
            "model": QWEN_MODEL,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.5,
            "top_p": 0.8,
        }
        req = urllib_request.Request(
            QWEN_OPENAI_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {QWEN_API_KEY}",
            },
            method="POST",
        )

        try:
            with urllib_request.urlopen(req, timeout=MODEL_TIMEOUT_SECONDS) as response:
                status = getattr(response, "status", 200)
                body = response.read().decode("utf-8")
                log_message(f"Qwen (OpenAI) status: {status}")
                return json.loads(body)
        except urllib_error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Qwen API returned HTTP {exc.code}") from exc
        except urllib_error.URLError as exc:
            raise RuntimeError(f"Qwen API request failed: {exc.reason}") from exc

    def _post_process_chat_text(self, text: str) -> str:
        text = _strip_markdown_fences(text)
        # 避免把结构化 JSON 直接展示给日常对话界面。
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                for key in ("response", "answer", "content", "message"):
                    if isinstance(parsed.get(key), str):
                        text = parsed[key]
                        break
        except Exception:
            pass

        text = _sanitize_text(text)
        replacements = {
            "AI助手": "我",
            "用户您好": "你好",
            "尊敬的用户": "你好",
        }
        for old, new in replacements.items():
            text = text.replace(old, new)

        # 让过度编号的回答更像日常可读的分段说明。
        text = re.sub(r"(?m)^\s*[•●]\s*", "- ", text)
        text = re.sub(r"(?m)^\s*(\d+)[、.]\s*", r"\1. ", text)
        return text.strip() or "我暂时没有生成有效内容，你可以换一种说法再问我一次。"

    def _chat_system_message(self) -> Dict[str, str]:
        return {
            "role": "system",
            "content": (
                "你是一名自然、耐心、专业的中文教学助手。回答要像日常对话一样清楚、亲切，不要机械套模板。"
                "优先直接回应用户当前问题；如果信息不足，只追问最关键的1到3个问题。"
                "如果用户在备课、做PPT、写教案，请先帮他梳理思路，再给出可执行建议。"
                "输出规范：只使用简体中文；不要输出乱码、控制字符、JSON、代码围栏或无关英文；"
                "段落要短，必要时用少量项目符号；不要堆砌官话和空泛口号。"
            ),
        }

    def _json_system_message(self) -> Dict[str, str]:
        return {"role": "system", "content": "你只能输出一个合法 JSON 对象，不要输出 markdown、注释、代码围栏或额外说明。"}

    def _extract_json_object(self, text: str) -> Dict[str, Any]:
        text = _strip_markdown_fences(text)
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            pass

        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start:end + 1])
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
        return {}

    def _qwen_chat(self, messages: List[Dict[str, str]]) -> str:
        if not QWEN_API_KEY:
            self._set_error("Qwen API key is not configured.")
            return ""

        try:
            payload_messages = [self._chat_system_message()] + _normalize_messages(messages)
            data = self._qwen_request_openai(payload_messages, max_tokens=1400)
            text = self._post_process_chat_text(self._extract_openai_text(data))
            if text:
                self._last_error = ""
                log_message(f"Qwen chat success, text length: {len(text)}")
                return text
            self._set_error(f"Qwen returned no usable text: {json.dumps(data, ensure_ascii=False)[:500]}")
        except Exception as exc:
            self._set_error(f"Qwen chat failed: {exc}")
        return ""

    def _qwen_generate_json(self, prompt: str) -> Dict[str, Any]:
        if not QWEN_API_KEY:
            self._set_error("Qwen API key is not configured.")
            return {}

        try:
            payload_messages = [
                self._json_system_message(),
                {"role": "user", "content": _sanitize_text(prompt)},
            ]
            data = self._qwen_request_openai(payload_messages, max_tokens=1600)
            text = self._extract_openai_text(data)
            if text:
                parsed = self._extract_json_object(text)
                if parsed:
                    self._last_error = ""
                    log_message("Qwen JSON success")
                    return parsed
            self._set_error(f"Qwen JSON parse failed: {json.dumps(data, ensure_ascii=False)[:500]}")
        except Exception as exc:
            self._set_error(f"Qwen generate_json failed: {exc}")
        return {}

    # ==================== 兜底模型（备用） ====================

    def _fallback_request(self, messages: List[Dict[str, str]], max_tokens: int = 512) -> Dict[str, Any]:
        """兜底模型API请求"""
        payload = {
            "model": FALLBACK_CHAT_MODEL,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.3,
            "top_p": 0.9,
        }
        req = urllib_request.Request(
            f"{FALLBACK_BASE_URL}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {FALLBACK_API_KEY}",
            },
            method="POST",
        )

        try:
            with urllib_request.urlopen(req, timeout=MODEL_TIMEOUT_SECONDS) as response:
                status = getattr(response, "status", 200)
                body = response.read().decode("utf-8")
                log_message(f"Fallback status: {status}")
                return json.loads(body)
        except urllib_error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Fallback API returned HTTP {exc.code}") from exc
        except urllib_error.URLError as exc:
            raise RuntimeError(f"Fallback API request failed: {exc.reason}") from exc

    def _extract_fallback_text(self, data: Dict[str, Any]) -> str:
        """从兜底模型响应中提取文本"""
        choices = data.get("choices", [])
        if not choices:
            return ""
        message = choices[0].get("message", {})
        return message.get("content", "").strip()

    def _fallback_chat(self, messages: List[Dict[str, str]]) -> str:
        """兜底模型对话"""
        if not FALLBACK_API_KEY:
            self._set_error("Fallback API key is not configured.")
            return ""

        try:
            payload_messages = [self._chat_system_message()] + _normalize_messages(messages)
            data = self._fallback_request(payload_messages, max_tokens=1200)
            text = self._post_process_chat_text(self._extract_fallback_text(data))
            if text:
                self._last_error = ""
                log_message(f"Fallback chat success, text length: {len(text)}")
                return text
            self._set_error(f"Fallback returned no usable text: {json.dumps(data, ensure_ascii=False)[:500]}")
        except Exception as exc:
            self._set_error(f"Fallback chat failed: {exc}")
        return ""

    def _fallback_generate_json(self, prompt: str) -> Dict[str, Any]:
        """兜底模型生成JSON"""
        if not FALLBACK_API_KEY:
            self._set_error("Fallback API key is not configured.")
            return {}

        try:
            payload_messages = [
                self._json_system_message(),
                {"role": "user", "content": _sanitize_text(prompt)},
            ]
            data = self._fallback_request(payload_messages, max_tokens=1200)
            text = self._extract_fallback_text(data)
            if text:
                parsed = self._extract_json_object(text)
                if parsed:
                    self._last_error = ""
                    log_message("Fallback JSON success")
                    return parsed
            self._set_error(f"Fallback JSON parse failed: {json.dumps(data, ensure_ascii=False)[:500]}")
        except Exception as exc:
            self._set_error(f"Fallback generate_json failed: {exc}")
        return {}

    def chat(self, messages: List[Dict[str, str]]) -> str:
        if LLM_MODE == 'offline':
            return self._offline_chat(messages)
        if LLM_MODE == 'api' and API_PROFILE == 'free':
            data = self._free_request([self._chat_system_message()] + _normalize_messages(messages))
            text = self._extract_openai_text(data)
            if not text:
                raise FreeAPIError('免费 API 没有返回有效回复，请稍后重试')
            return self._post_process_chat_text(text)
        if LLM_MODE == 'local':
            try:
                data = self._local_request([self._chat_system_message()] + _normalize_messages(messages))
                text = self._extract_openai_text(data)
                if not text: raise ValueError('Empty model response')
                return self._post_process_chat_text(text)
            except Exception as exc:
                raise RuntimeError('本机模型未完成回复，请检查模型服务后重试') from exc
        log_message(f"Chat with {len(messages)} messages")
        self._last_error = ""
        if not messages:
            return "请至少发送一条消息。"

        # 优先使用千问
        qwen_response = self._qwen_chat(messages)
        if qwen_response:
            return qwen_response

        log_message("Qwen failed, trying Fallback as fallback...")

        # 千问失败，尝试兜底模型
        fallback_response = self._fallback_chat(messages) if ALLOW_EXTERNAL_FALLBACK else ''
        if fallback_response:
            log_message("Using Fallback as fallback for chat.")
            return fallback_response

        # 都失败，使用本地fallback
        raise RuntimeError('在线模型未完成回复，请检查模型配置后重试')

    def generate_json(self, prompt: str) -> Dict[str, Any]:
        if LLM_MODE == 'offline':
            return self._generate_json_fallback(prompt)
        if LLM_MODE == 'api' and API_PROFILE == 'free':
            data = self._free_request([self._json_system_message(), {'role': 'user', 'content': prompt}], json_mode=True)
            result = self._extract_json_object(self._extract_openai_text(data))
            if not result:
                raise FreeAPIError('免费 API 未返回有效 JSON，当前模型可能不支持结构化生成')
            return result
        if LLM_MODE == 'local':
            try:
                data = self._local_request([self._json_system_message(), {'role': 'user', 'content': prompt}], json_mode=True)
                result = self._extract_json_object(self._extract_openai_text(data))
                if not isinstance(result, dict) or not result:
                    raise ValueError('Empty structured response')
                return result
            except Exception as exc:
                raise RuntimeError('本机模型未返回有效 JSON，请检查模型后重试') from exc
        log_message(f"Generate JSON with prompt length: {len(prompt)}")
        self._last_error = ""

        # 优先使用千问
        qwen_response = self._qwen_generate_json(prompt)
        if qwen_response:
            return qwen_response

        log_message("Qwen failed, trying Fallback as fallback...")

        # 千问失败，尝试兜底模型
        fallback_response = self._fallback_generate_json(prompt) if ALLOW_EXTERNAL_FALLBACK else {}
        if fallback_response:
            log_message("Using Fallback as fallback for JSON generation.")
            return fallback_response

        # 都失败，使用本地fallback
        log_message("Using local JSON fallback because all LLM services are unavailable.")
        raise RuntimeError('在线模型未返回有效 JSON，请检查配置后重试')

    def _free_request(self, messages, json_mode=False):
        settings = FreeAPISettings(FREE_API_PROVIDER, FREE_API_MODEL, FREE_API_KEY).validate()
        payload = {'model': settings.model, 'messages': messages, 'temperature': 0.3,
                   'max_tokens': 3000 if json_mode else 1600, **settings.extras()}
        if json_mode:
            payload['response_format'] = {'type': 'json_object'}
        try:
            with httpx.Client(timeout=FREE_API_TIMEOUT_SECONDS, trust_env=False, follow_redirects=False) as client:
                response = client.post(settings.base_url + '/chat/completions',
                    headers={'Authorization': 'Bearer ' + settings.api_key}, json=payload)
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict) or data.get('error'):
                    raise FreeAPIError('免费 API 返回错误，本次没有生成有效内容')
                choices = data.get('choices') or []
                if choices and choices[0].get('finish_reason') in {'length', 'content_filter'}:
                    raise FreeAPIError('免费 API 输出未完整生成，请缩短输入或分步生成课件')
                return data
        except httpx.HTTPStatusError as exc:
            raise provider_error(exc.response.status_code) from None
        except (httpx.HTTPError, ValueError):
            raise FreeAPIError('免费 API 连接超时或返回无效内容，请检查网络后重试') from None

    def _local_request(self, messages, json_mode=False):
        base = validate_local_endpoint(LOCAL_LLM_BASE_URL)
        payload = {'model': validate_local_model(LOCAL_LLM_MODEL), 'messages': messages, 'temperature': 0.3, 'max_tokens': 3000}
        if json_mode:
            payload['response_format'] = {'type': 'json_object'}
        with httpx.Client(timeout=LOCAL_MODEL_TIMEOUT_SECONDS, trust_env=False, follow_redirects=False) as client:
            response = client.post(base + '/chat/completions', json=payload)
            response.raise_for_status()
            return response.json()

    def _offline_chat(self, messages):
        question = next((m.get('content', '') for m in reversed(messages) if m.get('role') == 'user'), '')
        return ('当前为免费离线演示模式，可演示资料检索、备课流程、课件与教案导出。'
                '\n如需回答具体知识问题，请上传可检索的文字资料；没有足够资料时不会编造答案。'
                '\n也可以在“模型与免费 API”中查看云端免费接口的接入方法，进行开放式对话。'
                f'\n已记录你的需求：{question[:300]}')

    async def stream_chat(self, messages):
        if LLM_MODE == 'offline':
            yield self._offline_chat(messages)
            return
        local = LLM_MODE == 'local'
        free = not local and API_PROFILE == 'free'
        settings = FreeAPISettings(FREE_API_PROVIDER, FREE_API_MODEL, FREE_API_KEY).validate() if free else None
        base = LOCAL_LLM_BASE_URL if local else QWEN_OPENAI_URL.rsplit('/chat/completions', 1)[0]
        if local:
            base = validate_local_endpoint(base)
            validate_local_model(LOCAL_LLM_MODEL)
        if settings:
            base = settings.base_url
        if not local and not free and not QWEN_API_KEY:
            raise RuntimeError('请先配置在线模型密钥，或使用免费离线模式')
        headers = {} if local else {'Authorization': 'Bearer ' + (settings.api_key if settings else QWEN_API_KEY)}
        payload = {'model': LOCAL_LLM_MODEL if local else settings.model if settings else QWEN_MODEL,
                   'messages': [self._chat_system_message()] + _normalize_messages(messages),
                   'stream': True, 'max_tokens': 2000, 'temperature': 0.5}
        if settings:
            payload.update(settings.extras())
        timeout = LOCAL_MODEL_TIMEOUT_SECONDS if local else FREE_API_TIMEOUT_SECONDS if free else MODEL_TIMEOUT_SECONDS
        completed = False
        async with httpx.AsyncClient(timeout=timeout, trust_env=False, follow_redirects=False) as client:
            async with client.stream('POST', base + '/chat/completions', headers=headers, json=payload) as response:
                if settings and response.status_code >= 300:
                    raise provider_error(response.status_code)
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith('data:'):
                        continue
                    data = line[5:].strip()
                    if not data:
                        continue
                    if data == '[DONE]':
                        completed = True
                        break
                    item = json.loads(data)
                    if item.get('error'):
                        raise RuntimeError('Model stream failed')
                    choices = item.get('choices') or []
                    if choices and choices[0].get('finish_reason') in {'length', 'content_filter'}:
                        raise RuntimeError('模型回复未完整生成，请缩短问题后重试')
                    content = choices[0].get('delta', {}).get('content') if choices else None
                    if isinstance(content, str) and content:
                        yield content
        if not completed:
            raise RuntimeError('模型连接提前结束，回复未完成')

    def _generate_json_fallback(self, prompt: str) -> Dict[str, Any]:
        if "教学要素" in prompt:
            return {
                "teaching_objectives": ["理解基本概念", "掌握核心技能", "形成应用能力"],
                "knowledge_points": ["知识点1", "知识点2", "知识点3"],
                "logical_order": ["导入", "讲解", "练习", "总结"],
                "key_difficulties": {"key": ["重点1", "重点2"], "difficulties": ["难点1", "难点2"]},
                "style_preference": "学术",
                "target_audience": "大学生",
                "topic": "课程主题",
            }

        if "课件生成指令集" in prompt or "ppt_structure" in prompt:
            return {
                "instruction_set": {
                    "courseware_title": "课程课件",
                    "target_audience": "大学生",
                    "style": "清新简约（浅色系）",
                    "dialogue_summary": "基于现有对话整理出的教学需求摘要。",
                    "missing_information": [],
                    "coach_questions": [],
                    "ppt_structure": {
                        "cover": {"title": "课程课件", "subtitle": "基于 AI 生成", "elements": ["课程课件"]},
                        "table_of_contents": {"title": "目录", "sections": ["概述", "内容", "总结"]},
                        "content_pages": [
                            {
                                "title": "概述",
                                "content": ["课程介绍", "学习目标", "课程结构"],
                                "image_suggestion": "课程相关图片",
                                "notes": "课程概述",
                            }
                        ],
                        "summary": {"title": "总结", "content": ["课程总结", "学习收获"]},
                    },
                    "lesson_plan": {
                        "teaching_objectives": ["理解基本概念", "掌握核心技能"],
                        "key_points": ["重点1", "重点2"],
                        "difficulties": ["难点1", "难点2"],
                        "teaching_process": [],
                        "classroom_activities": [],
                        "homework": [],
                    },
                    "animations": [],
                    "games": [],
                }
            }

        if "修改意见" in prompt:
            return {
                "target": "内容页",
                "target_index": 2,
                "operation": "replace",
                "content": "修改后的内容",
                "confidence": 0.9,
                "clarification_needed": False,
            }

        return {"response": "fallback"}

    def _chat_fallback(self, messages: List[Dict[str, str]], error: str) -> str:
        latest_user = ""
        for message in reversed(messages):
            if message.get("role") == "user":
                latest_user = str(message.get("content", "")).strip()
                break

        if not latest_user:
            return "当前模型服务不可用，请先告诉我这节课的主题、对象和时长，我可以先帮你梳理需求。"

        lowered = latest_user.lower()
        if any(keyword in lowered for keyword in ["ppt", "课件", "幻灯片"]):
            return (
                "当前在线模型暂时不可用，我先按本地模式继续协助你。"
                "请补充这 4 项信息：1. 课程主题 2. 授课对象 3. 时长 4. 你希望的课件风格。"
                f"\n已识别到你的目标是生成 PPT。模型错误信息：{error}"
            )

        if any(keyword in latest_user for keyword in ["教案", "教学设计", "lesson"]):
            return (
                "当前在线模型暂时不可用，但我仍然可以继续整理教案输入。"
                "请补充教学目标、重点难点、课堂流程和作业安排，我会继续为生成教案做准备。"
                f"\n模型错误信息：{error}"
            )

        return (
            "当前在线模型暂时不可用，我已切换到本地兜底模式。"
            "你可以继续描述课程主题、授课对象、时长、重点难点和参考资料，我会继续帮你整理生成所需信息。"
            f"\n模型错误信息：{error}"
        )


llm_service = LLMService()
