"""Feedback Analyzer - Analyze user feedback and generate modification instructions."""

import json
from typing import Dict, Any, List
from app.services.llm_service import llm_service
import os
from datetime import datetime

# 日志文件路径
LOG_FILE = os.path.join(os.path.dirname(__file__), "feedback_analyzer.log")

def log_message(message: str):
    # Full prompts and model output are intentionally not written to disk.
    return None


class FeedbackAnalyzer:
    """Analyze user feedback and generate modification instructions."""

    def __init__(self):
        """Initialize feedback analyzer."""
        log_message("Feedback Analyzer initialized")

    def analyze_feedback(self, feedback: str, current_courseware: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Analyze user feedback and generate modification instructions.

        Args:
            feedback: User feedback text
            current_courseware: Current courseware content (optional)

        Returns:
            Structured modification instructions
        """
        log_message(f"Analyzing feedback: {feedback[:100]}...")

        system_prompt = """你是一个专业的课件修改意见分析器。分析用户对PPT的修改意见，识别修改的目标和类型，返回结构化的修改指令。

请严格返回JSON格式，不要包含任何其他文字。格式如下：
{
    "target": "修改目标",
    "target_index": 0,  // 目标索引（如页面索引）
    "operation": "replace|delete|add|reorder",  // 修改类型
    "content": "修改内容",
    "confidence": 0.9,  // 置信度
    "clarification_needed": false  // 是否需要进一步澄清
}

要求：
1. 准确识别修改的目标，如"封面"、"目录页"、"内容页"等
2. 准确识别修改类型，如替换、删除、添加、调整顺序
3. 提取修改内容，保持语义完整
4. 计算置信度，范围0-1
5. 如果修改意见不明确，设置clarification_needed为true
6. 确保JSON格式正确，可被json.loads()解析"""

        # 构建提示词
        prompt = f"{system_prompt}\n\n用户修改意见：{feedback}\n\n当前课件：{json.dumps(current_courseware, ensure_ascii=False) if current_courseware else '无'}"
        log_message(f"Prompt length: {len(prompt)}")
        log_message(f"Prompt: {prompt[:100]}...")  # 打印前100个字符

        try:
            # 调用LLM生成JSON响应
            log_message("Calling LLM service...")
            result = llm_service.generate_json(prompt)
            log_message(f"LLM result type: {type(result)}")
            log_message(f"LLM result: {result}")

            # 确保返回的是字典格式
            if not isinstance(result, dict):
                log_message("LLM result is not a dict, trying again with simpler prompt")
                # 使用更简单的提示词再次尝试
                simple_prompt = f"分析以下修改意见：{feedback}\n返回修改目标、类型和内容"
                result = llm_service.generate_json(simple_prompt)
                log_message(f"LLM result after retry: {result}")

            # 再次检查结果
            if not isinstance(result, dict):
                log_message("LLM result is still not a dict, using default structure")
                # 使用默认结构
                result = {
                    "target": "未知",
                    "target_index": 0,
                    "operation": "replace",
                    "content": feedback,
                    "confidence": 0.5,
                    "clarification_needed": True
                }
            else:
                # 确保所有必要字段存在
                required_fields = ["target", "target_index", "operation", "content", "confidence", "clarification_needed"]
                for field in required_fields:
                    if field not in result:
                        if field == "target_index":
                            result[field] = 0
                        elif field == "confidence":
                            result[field] = 0.5
                        elif field == "clarification_needed":
                            result[field] = False
                        else:
                            result[field] = ""

                # 确保操作类型有效
                valid_operations = ["replace", "delete", "add", "reorder"]
                if result.get("operation") not in valid_operations:
                    result["operation"] = "replace"

                # 确保置信度在合理范围内
                confidence = result.get("confidence", 0.5)
                if not isinstance(confidence, (int, float)) or confidence < 0 or confidence > 1:
                    result["confidence"] = 0.5

        except Exception as e:
            log_message(f"Analyze feedback error: {e}")
            import traceback
            traceback.print_exc()
            # 返回默认结构
            result = {
                "target": "未知",
                "target_index": 0,
                "operation": "replace",
                "content": feedback,
                "confidence": 0.5,
                "clarification_needed": True
            }

        log_message(f"Analyzed feedback: {result.get('target', '未知')}")
        log_message(f"Operation: {result.get('operation', 'replace')}")
        log_message(f"Confidence: {result.get('confidence', 0.5)}")
        return result

    def generate_modification_instructions(self, feedbacks: List[str], current_courseware: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """
        Generate modification instructions from multiple feedbacks.

        Args:
            feedbacks: List of user feedbacks
            current_courseware: Current courseware content (optional)

        Returns:
            List of structured modification instructions
        """
        log_message(f"Generating modification instructions from {len(feedbacks)} feedbacks")

        instructions = []
        for feedback in feedbacks:
            instruction = self.analyze_feedback(feedback, current_courseware)
            instructions.append(instruction)

        log_message(f"Generated {len(instructions)} modification instructions")
        return instructions


# 全局FeedbackAnalyzer实例
feedback_analyzer = FeedbackAnalyzer()
