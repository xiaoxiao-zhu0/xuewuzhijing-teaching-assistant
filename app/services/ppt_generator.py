import uuid
"""PPT Generator - Generate PowerPoint presentations from AI."""

import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from app.config import COURSEWARE_DIR
from app.services.courseware_store import load_manifest, update_manifest
from app.services.llm_service import llm_service

LOG_FILE = os.path.join(os.path.dirname(__file__), 'ppt_generator.log')


def log_message(message: str):
    # Full prompts and model output are intentionally not written to disk.
    return None


class PPTGenerator:
    def __init__(self):
        self.output_dir = COURSEWARE_DIR
        self.assets_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'assets', 'ppt_backgrounds')
        self.background_images = self._load_background_images()
        os.makedirs(self.output_dir, exist_ok=True)
        log_message(f'PPT Generator initialized. Output dir: {self.output_dir}')

    def _load_background_images(self) -> List[str]:
        directory = Path(self.assets_dir)
        if not directory.exists():
            return []
        images = []
        for ext in ('*.jpg', '*.jpeg', '*.png', '*.webp'):
            images.extend(str(path) for path in sorted(directory.glob(ext)))
        return images

    def _default_outline(self, title: str) -> Dict[str, Any]:
        title = self._derive_courseware_title(title, [], '教学课件')
        return {
            'title': title,
            'slides': self._rich_teaching_slides(title),
            'animations': [],
            'games': [],
        }

    def _short_topic(self, title: str) -> str:
        topic = re.sub(r'\s+', ' ', str(title or '').strip())
        topic = self._clean_courseware_title(topic) or topic
        topic = re.sub(r'(教学课件|课件)$', '', topic).strip() or '本课主题'
        return topic[:32] or '本课主题'

    def _is_prompt_wrapper(self, text: str) -> bool:
        lowered = str(text or '').lower()
        bad_tokens = (
            '基于以下对话',
            '基于以下教学要素',
            '用户最终需求',
            '待分析文本',
            'conversation_history',
            'teaching_elements',
            'ppt_structure',
            'content_pages',
            '生成一个 ppt',
            '生成一个PPT'.lower(),
            '请根据',
            'json',
            '{"',
            "{'",
            '\\n',
        )
        return any(token in lowered for token in bad_tokens) or lowered.count('{') + lowered.count('}') >= 1

    def _clean_courseware_title(self, value: Any) -> str:
        text = re.sub(r'\s+', ' ', str(value or '').strip())
        if not text:
            return ''

        quoted = re.search(r'《([^》]{2,28})》', text)
        if quoted:
            candidate = quoted.group(1).strip()
            if not self._is_prompt_wrapper(candidate):
                return candidate

        topic_match = re.search(r'(?:主题|课题|知识点|内容)[:：]\s*([^；;，,。.!！?\s]{2,28})', text)
        if topic_match:
            text = topic_match.group(1).strip()

        if self._is_prompt_wrapper(text) or any(token in text for token in ('请先和我确认', 'PPT_', '[', ']')):
            return ''

        text = re.sub(r'^(请|帮我|我想|我要|需要|给我|麻烦)?(做|制作|生成|设计|写)?(一节|一个|一份|一套)?', '', text)
        text = re.sub(r'(的)?(PPT|ppt|教学课件|课件|微课|教学方案|教学设计)$', '', text).strip(' ：:，,。')
        text = re.sub(r'^(关于|围绕)', '', text).strip(' ：:，,。')
        generic = {'课程', '课程课件', '教学课件', '未命名课件', '课堂课件', '完整课堂课件', '学习目标', '课堂总结', '目录'}
        if not text or text in generic:
            return ''
        if len(text) > 28:
            return ''
        return text

    def _derive_courseware_title(
        self,
        preferred: Any,
        slides: Optional[List[Dict[str, Any]]] = None,
        fallback: str = '教学课件',
    ) -> str:
        candidates: List[Any] = [preferred]
        for slide in slides or []:
            candidates.append(slide.get('title'))
            candidates.extend(self._as_text_list(slide.get('content'))[:3])

        for candidate in candidates:
            title = self._clean_courseware_title(candidate)
            if title:
                return f'{title}教学课件'

        fallback_title = self._clean_courseware_title(fallback)
        return f'{fallback_title}教学课件' if fallback_title else '教学课件'

    def _topic_from_teaching_elements(self, teaching_elements: Optional[Dict[str, Any]], instruction: str = '') -> str:
        if not isinstance(teaching_elements, dict):
            return self._derive_courseware_title(instruction, [], '教学课件')

        candidates: List[Any] = [
            teaching_elements.get('topic'),
            teaching_elements.get('course_title'),
            teaching_elements.get('title'),
        ]
        for key in ('knowledge_points', 'teaching_objectives', 'logical_order'):
            values = teaching_elements.get(key)
            if isinstance(values, list):
                candidates.extend(values[:4])

        for candidate in candidates:
            title = self._clean_courseware_title(candidate)
            if title:
                return f'{title}教学课件'

        return self._derive_courseware_title(instruction, [], '教学课件')

    def _requirement_from_teaching_elements(self, teaching_elements: Dict[str, Any], instruction: str) -> str:
        title = self._topic_from_teaching_elements(teaching_elements, instruction)
        topic = re.sub(r'(教学课件|课件)$', '', title).strip() or '本课主题'
        objectives = teaching_elements.get('teaching_objectives') if isinstance(teaching_elements, dict) else []
        knowledge = teaching_elements.get('knowledge_points') if isinstance(teaching_elements, dict) else []
        order = teaching_elements.get('logical_order') if isinstance(teaching_elements, dict) else []
        difficulties = (teaching_elements.get('key_difficulties') or {}) if isinstance(teaching_elements, dict) else {}
        clean_instruction = self._clean_courseware_title(instruction) or topic
        return (
            f'课件主题：{topic}\n'
            f'用户需求：{clean_instruction}\n'
            f'教学目标：{json.dumps(objectives or [], ensure_ascii=False)}\n'
            f'核心知识点：{json.dumps(knowledge or [topic], ensure_ascii=False)}\n'
            f'教学顺序：{json.dumps(order or [], ensure_ascii=False)}\n'
            f'重点难点：{json.dumps(difficulties, ensure_ascii=False)}\n'
            '请生成一套课堂可直接使用的完整教学 PPT。'
        )

    def _safe_output_filename(self, title: str, timestamp: str) -> str:
        safe_title = ''.join(char for char in str(title or 'ppt') if char.isalnum() or char in ' -_')[:24] or 'ppt'
        return f'{safe_title}_{timestamp}_{uuid.uuid4().hex[:8]}.pptx'

    def _rich_teaching_slides(self, title: str) -> List[Dict[str, Any]]:
        topic = self._short_topic(title)
        return [
            {
                'type': 'title',
                'title': topic,
                'content': ['完整课堂课件', '包含导入、讲解、示例、互动、练习与作业'],
                'notes': '开场说明本节课主题、学习路径和课堂产出。',
            },
            {
                'type': 'content',
                'title': '学习目标与课堂产出',
                'content': [
                    f'知识目标：能够说清“{topic}”的核心概念、适用场景与基本流程。',
                    '能力目标：能够根据题目或情境选择合适的方法，并完整表达解题步骤。',
                    '素养目标：形成先分析条件、再选择策略、最后验证结果的学习习惯。',
                    '课堂产出：完成 1 次小组讨论、1 道教师示范题和 2 道随堂练习。',
                    '评价方式：通过提问、板演、同伴互评和出口题检查学习效果。',
                ],
                'notes': '建议用 1 分钟说明“学完要会什么”，让学生带着目标进入课堂。',
            },
            {
                'type': 'content',
                'title': '情境导入：从问题进入新课',
                'content': [
                    f'展示一个与“{topic}”相关的真实问题或生活化案例，引发学生已有经验。',
                    '请学生先独立思考 30 秒，再用一句话说出自己的初步判断。',
                    '追问：如果条件发生变化，原来的方法是否仍然适用？为什么？',
                    '教师板书学生回答中的关键词，保留正确思路，也标出容易误解的点。',
                    '自然过渡：今天我们要把零散经验整理成可复用的方法。',
                ],
                'notes': '导入不要直接给答案，重点是制造认知冲突并连接新知。',
            },
            {
                'type': 'content',
                'title': '核心概念：先建立清晰定义',
                'content': [
                    f'用一句学生能听懂的话解释“{topic}”中的核心概念，避免只背定义。',
                    '拆分关键词：对象是什么、条件是什么、要解决的问题是什么。',
                    '给出正例：展示一个符合条件的典型例子，并说明它为什么成立。',
                    '给出反例：展示一个看似相似但不符合条件的例子，帮助学生区分边界。',
                    '板书建议：用“概念-条件-结论”三栏结构形成知识框架。',
                    '检查理解：请学生用自己的话复述概念，不要求逐字背诵。',
                ],
                'notes': '这一页适合慢讲，确保概念边界清楚再进入方法步骤。',
            },
            {
                'type': 'content',
                'title': '方法流程：把思路变成步骤',
                'content': [
                    '第一步：读题并圈出已知条件、限制条件和最终问题。',
                    '第二步：判断本题属于哪一类问题，选择对应的分析路径。',
                    '第三步：按步骤操作，每一步都说明“为什么这样做”。',
                    '第四步：检查结果是否满足题目条件，避免只得到形式答案。',
                    '第五步：总结可迁移的方法，形成下次遇到类似题目的解题模板。',
                    '教师提示：流程图比长段文字更适合放在黑板或投影上。',
                ],
                'notes': '讲解时可以配合箭头流程，让学生看到思维推进过程。',
            },
            {
                'type': 'content',
                'title': '教师示范：完整讲解一道例题',
                'content': [
                    f'例题设置：选择一个能体现“{topic}”核心方法的中等难度题目。',
                    '审题示范：教师边读题边标注关键词，说明每个条件的作用。',
                    '过程示范：每一步都写出依据，不跳步，不只展示最终答案。',
                    '易错提醒：指出学生可能漏掉的条件、混淆的概念或计算中的陷阱。',
                    '反思提升：把本题方法概括成 2-3 条可迁移的解题经验。',
                    '课堂追问：如果把某个条件改掉，解法会发生什么变化？',
                ],
                'notes': '这是整节课的样板页，要让学生看到规范表达和思考过程。',
            },
            {
                'type': 'content',
                'title': '学生练习：从模仿到独立完成',
                'content': [
                    '练习 1：与例题结构相同，帮助学生模仿刚刚学到的步骤。',
                    '练习 2：改变一个关键条件，检查学生是否真正理解方法适用范围。',
                    '练习 3：设置一个开放追问，让学生解释自己的选择和理由。',
                    '教师巡视：重点关注中等生的卡点和基础薄弱学生的起步困难。',
                    '同伴互评：让学生用“步骤是否完整、依据是否清楚”进行检查。',
                    '反馈方式：选择 1 个典型正确答案和 1 个典型错误答案做全班讲评。',
                ],
                'notes': '练习要分层，不要只给同一难度的重复题。',
            },
            {
                'type': 'content',
                'title': '课堂互动：提问、讨论与即时反馈',
                'content': [
                    '快速投票：让学生判断一个说法是否正确，并说明选择理由。',
                    '小组讨论：每组用 2 分钟比较两种解法的优劣，形成共同答案。',
                    '随机点名：请不同层次学生分别回答“步骤、依据、易错点”。',
                    '教师追问：为什么不能直接套公式？有没有更简洁的方法？',
                    '即时纠偏：把学生错误转化为全班可讨论的学习资源。',
                    '互动目标：让课堂从“听懂”走向“说清、做对、能迁移”。',
                ],
                'notes': '互动环节建议控制节奏，问题要短，反馈要及时。',
            },
            {
                'type': 'content',
                'title': '易错点辨析与方法巩固',
                'content': [
                    '易错点 1：只记结论，不理解条件，导致换题后无法迁移。',
                    '易错点 2：步骤缺失，答案看似正确但推理过程不完整。',
                    '易错点 3：忽略边界条件或特殊情况，造成结果不成立。',
                    '辨析方法：用“为什么错、错在哪里、怎样改”三问处理错误。',
                    '巩固策略：将正确步骤整理成检查清单，做题后逐项核对。',
                    '教师提醒：错误不是扣分点展示，而是理解深化的入口。',
                ],
                'notes': '这一页适合结合学生课堂生成的问题实时调整讲解。',
            },
            {
                'type': 'summary',
                'title': '课堂总结与课后任务',
                'content': [
                    f'知识回顾：本节课围绕“{topic}”建立了概念、流程和应用方法。',
                    '方法回顾：先分析条件，再选择路径，最后检查结果和表达过程。',
                    '学生自评：我能否独立说清概念？能否完整做出一道同类题？',
                    '课后任务：完成基础题、提升题各 1 组，并整理错题原因。',
                    '拓展任务：尝试把本节方法应用到一个新的生活或学科情境中。',
                    '下节衔接：带着练习中的疑问进入下一节课的深化学习。',
                ],
                'notes': '总结要回到学习目标，并给出明确可执行的作业。',
            },
        ]

    def _teaching_fillers(self, slide_title: str) -> List[str]:
        return [
            f'教师讲解：围绕“{slide_title}”先给出一句话结论，再展开原因。',
            '课堂追问：请学生说明“为什么这样做”，检查是否真正理解。',
            '易错提醒：指出本页最容易混淆的条件、步骤或边界。',
            '板书提示：保留关键词、流程箭头和最终结论，便于学生记录。',
            '练习任务：安排 1 个即时判断或小练习，并当场反馈。',
        ]

    def _ensure_teaching_depth(self, title: str, slides: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        normalized = [self._normalize_slide(slide, idx) for idx, slide in enumerate(slides or [])]
        if not normalized:
            return self._rich_teaching_slides(title)

        if normalized[0].get('type') != 'title':
            normalized.insert(
                0,
                {
                    'type': 'title',
                    'title': self._short_topic(title),
                    'content': ['完整课堂课件', '包含导入、讲解、示例、互动、练习与作业'],
                    'notes': '开场说明本节课主题、学习路径和课堂产出。',
                },
            )
        else:
            title_content = self._as_text_list(normalized[0].get('content'))
            if len(title_content) < 2:
                normalized[0] = {
                    **normalized[0],
                    'content': title_content + ['完整课堂课件', '包含导入、讲解、示例、互动、练习与作业'],
                    'notes': normalized[0].get('notes') or '开场说明本节课主题、学习路径和课堂产出。',
                }

        generic_titles = {'目录', '概述', '内容', '核心内容', '课程课件', '总结'}
        content_slides = [slide for slide in normalized if slide.get('type') != 'title']
        sparse_count = sum(1 for slide in content_slides if len(self._as_text_list(slide.get('content'))) < 4)
        generic_count = sum(1 for slide in content_slides if str(slide.get('title', '')).strip() in generic_titles)
        too_thin = len(normalized) < 8 or sparse_count >= max(2, len(content_slides) // 2) or generic_count >= 2

        if too_thin:
            rich = self._rich_teaching_slides(title or normalized[0].get('title', '教学课件'))
            merged: List[Dict[str, Any]] = [normalized[0] if normalized and normalized[0].get('type') == 'title' else rich[0]]

            for slide in normalized[1:]:
                content = self._as_text_list(slide.get('content'))
                slide_title = str(slide.get('title', '')).strip()
                if len(content) >= 4 and slide_title not in generic_titles:
                    merged.append({**slide, 'content': content[:8]})

            existing_titles = {str(slide.get('title', '')).strip() for slide in merged}
            for slide in rich[1:]:
                if str(slide.get('title', '')).strip() not in existing_titles:
                    merged.append(slide)
                    existing_titles.add(str(slide.get('title', '')).strip())
                if len(merged) >= 12:
                    break
            return merged[:12]

        enriched: List[Dict[str, Any]] = []
        for slide in normalized:
            content = self._as_text_list(slide.get('content'))
            if slide.get('type') != 'title' and len(content) < 5:
                for filler in self._teaching_fillers(str(slide.get('title', '本页内容'))):
                    if len(content) >= 6:
                        break
                    if filler not in content:
                        content.append(filler)
            enriched.append({**slide, 'content': content[:8]})
        return enriched[:14]

    def _as_text_list(self, value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, dict):
            return [f"{key}：{val}" for key, val in value.items() if str(val).strip()]
        text = str(value).strip()
        if not text:
            return []
        lines = [line.strip(" -•\t") for line in re.split(r"[\n\r]+", text) if line.strip(" -•\t")]
        return lines or [text]

    def _normalize_slide(self, slide: Any, index: int) -> Dict[str, Any]:
        if not isinstance(slide, dict):
            return {"type": "content", "title": f"第 {index + 1} 页", "content": self._as_text_list(slide)}
        slide_type = str(slide.get("type") or "content")
        title = str(slide.get("title") or slide.get("heading") or f"第 {index + 1} 页").strip()
        content = self._as_text_list(slide.get("content") or slide.get("points") or slide.get("bullets"))
        notes = str(slide.get("notes") or "").strip()
        return {"type": slide_type, "title": title, "content": content, "notes": notes}

    def _normalize_outline(self, outline: Dict[str, Any], fallback_title: str) -> Dict[str, Any]:
        if not isinstance(outline, dict):
            return self._default_outline(fallback_title)
        raw_title = str(outline.get("title") or fallback_title or "教学课件").strip()
        raw_slides = outline.get("slides") or []
        if not isinstance(raw_slides, list):
            raw_slides = []
        slides = [self._normalize_slide(slide, index) for index, slide in enumerate(raw_slides)]
        title = self._derive_courseware_title(raw_title, slides, fallback_title)
        if not slides:
            slides = self._default_outline(title)["slides"]
        if slides[0].get("type") != "title":
            slides.insert(0, {"type": "title", "title": title, "content": [outline.get("subtitle") or "基于 AI 生成的教学课件"]})
        else:
            slides[0]["title"] = title
        slides = self._ensure_teaching_depth(title, slides)
        if slides and slides[0].get("type") == "title":
            slides[0]["title"] = title
        return {
            **outline,
            "title": title,
            "slides": slides[:20],
            "animations": [],
            "games": outline.get("games") if isinstance(outline.get("games"), list) else [],
        }

    def _validate_pptx(self, output_path: str) -> None:
        try:
            with ZipFile(output_path) as archive:
                names = set(archive.namelist())
                if "[Content_Types].xml" not in names or "ppt/presentation.xml" not in names:
                    raise ValueError("PPTX 文件结构不完整")
        except BadZipFile as exc:
            raise ValueError("PPTX 文件损坏，无法打开") from exc

    def _generate_outline(self, requirement: str) -> Dict[str, Any]:
        system_prompt = """你是专业一线教师和课件设计师。请根据用户需求生成可直接用于课堂授课的 PPT 大纲，并严格返回 JSON。
字段包括：title、subtitle、target_audience、duration、slides、games。
课件要求：
1. 普通课程总页数 9 到 12 页，不能只生成“目录/概述/内容/总结”。
2. 每个内容页给出 5 到 7 条可讲授、可执行的课堂内容，必须是完整句子。
3. 必须覆盖：学习目标、情境导入、核心概念、方法流程、教师示范、学生练习、课堂互动、易错辨析、课堂总结与作业。
4. 每页 notes 写教师讲解提示，方便老师照着上课。
5. 风格清新、浅色、简洁、美观；animations 必须为空数组 []。
6. title 必须是教学主题或核心知识点提炼出的短标题，例如“冒泡排序教学课件”；禁止包含“基于以下教学要素、基于以下对话、用户最终需求、生成一个PPT、JSON、{、}”。
7. 所有页面内容都必须围绕真实教学主题展开，不能把生成指令、JSON 字段或对话包装文本当作知识点。
8. 不要输出 JSON 以外的内容。"""
        prompt = f"{system_prompt}\n\n用户需求：{requirement}"
        log_message(f'Prompt length: {len(prompt)}')
        result = llm_service.generate_json(prompt)

        if not isinstance(result, dict):
            return self._normalize_outline(self._default_outline(requirement), requirement)
        if 'slides' not in result or not result.get('slides'):
            return self._normalize_outline(self._default_outline(result.get('title') or requirement), requirement)
        return self._normalize_outline(result, requirement[:20] or '教学课件')

    def _match_slide(self, slides: List[Dict[str, Any]], slide_title: str) -> Optional[Dict[str, Any]]:
        if not slide_title:
            return None
        for slide in slides:
            title = str(slide.get('title', ''))
            if slide_title in title or title in slide_title:
                return slide
        return None

    def _normalize_interactions(self, items: List[Dict[str, Any]], kind: str) -> List[Dict[str, str]]:
        normalized: List[Dict[str, str]] = []
        for item in items or []:
            if isinstance(item, str):
                normalized.append({'slide_title': '', kind: item, 'purpose': ''})
                continue
            if not isinstance(item, dict):
                continue
            normalized.append(
                {
                    'slide_title': str(item.get('slide_title', '') or ''),
                    kind: str(item.get(kind, '') or ''),
                    'purpose': str(item.get('purpose', '') or ''),
                }
            )
        return normalized

    def _attach_interactions(self, slides: List[Dict[str, Any]], animations: List[Dict[str, Any]], games: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        working_slides = [dict(slide) for slide in slides]
        game_items = self._normalize_interactions(games, 'game')
        unmatched: List[str] = []

        for item in game_items:
            text = f"互动习题：{item['game']}" + (f"（{item['purpose']}）" if item['purpose'] else '')
            target = self._match_slide(working_slides, item['slide_title'])
            if target:
                target.setdefault('content', []).append(text)
            else:
                unmatched.append(text)

        if unmatched:
            working_slides.append(
                {
                    'type': 'content',
                    'title': '课堂互动设计',
                    'content': unmatched,
                    'notes': '这一页用于展示建议加入课件中的互动习题。',
                }
            )
        return working_slides

    def _create_presentation(self, outline: Dict[str, Any]) -> Any:
        from pptx import Presentation
        from pptx.util import Inches

        prs = Presentation()
        prs.slide_width = Inches(10)
        prs.slide_height = Inches(7.5)
        blank_layout = prs.slide_layouts[6]

        for idx, slide_data in enumerate(outline.get('slides', [])):
            slide = prs.slides.add_slide(blank_layout)
            slide_type = slide_data.get('type', 'content')
            if slide_type == 'title':
                self._add_title_slide(slide, slide_data, idx)
            elif slide_type == 'summary':
                self._add_summary_slide(slide, slide_data, idx)
            else:
                self._add_content_slide(slide, slide_data, idx)
        return prs

    def _theme_palette(self, index: int) -> Dict[str, str]:
        """Professional education theme colors - compliant with Chinese regulations."""
        themes = [
            {'bg': 'EAF6FF', 'accent': '2F80ED', 'text': '16324F', 'sub': 'F6FBFF', 'content_bg': 'FFFFFF'},
            {'bg': 'EAFBF7', 'accent': '17A589', 'text': '11443A', 'sub': 'F7FFFC', 'content_bg': 'FFFFFF'},
            {'bg': 'F2F8EE', 'accent': '5FA35A', 'text': '233B20', 'sub': 'FAFDF8', 'content_bg': 'FFFFFF'},
            {'bg': 'F5F8FF', 'accent': '4F78D1', 'text': '1F2F57', 'sub': 'FAFCFF', 'content_bg': 'FFFFFF'},
        ]
        return themes[index % len(themes)]

    def _apply_slide_background(self, slide, theme: Dict[str, str], index: int) -> None:
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches

        # Full-page background image from style pool (optional)
        bg_path = ''
        if self.background_images:
            bg_path = self.background_images[index % len(self.background_images)]
        if bg_path and os.path.exists(bg_path):
            slide.shapes.add_picture(bg_path, Inches(0), Inches(0), width=Inches(10), height=Inches(7.5))
        else:
            # Fallback: soft ink-style background blocks
            bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(10), Inches(7.5))
            bg.fill.solid()
            bg.fill.fore_color.rgb = RGBColor.from_string(theme['bg'])
            bg.line.fill.background()
            ink = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(-0.8), Inches(4.7), Inches(7.2), Inches(3.8))
            ink.fill.solid()
            ink.fill.fore_color.rgb = RGBColor.from_string(theme['accent'])
            ink.fill.transparency = 0.85
            ink.line.fill.background()
            mist = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(5.8), Inches(-0.6), Inches(5.6), Inches(3.2))
            mist.fill.solid()
            mist.fill.fore_color.rgb = RGBColor.from_string('FFFFFF')
            mist.fill.transparency = 0.32
            mist.line.fill.background()

        # Very light wash to keep the image visible while making text readable
        wash = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(10), Inches(7.5))
        wash.fill.solid()
        wash.fill.fore_color.rgb = RGBColor.from_string('FFFFFF')
        wash.fill.transparency = 0.58
        wash.line.fill.background()

    def _add_title_slide(self, slide, slide_data: Dict[str, Any], index: int):
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN
        from pptx.util import Inches, Pt
        from pptx.enum.shapes import MSO_SHAPE

        theme = self._theme_palette(index)
        self._apply_slide_background(slide, theme, index)

        # Soft center text area over image
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(1.35), Inches(8.2), Inches(4.8))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor.from_string('FFFFFF')
        card.fill.transparency = 0.28
        card.line.fill.background()

        # Title with larger font and better styling - 固定宽度，自动换行
        title = slide.shapes.add_textbox(Inches(1), Inches(2.0), Inches(8), Inches(1.8))
        title_text_frame = title.text_frame
        title_text_frame.word_wrap = True  # 启用自动换行
        # 不设置auto_size，保持固定大小
        paragraph = title_text_frame.paragraphs[0]
        paragraph.text = slide_data.get('title', '标题')
        paragraph.font.size = Pt(40)
        paragraph.font.bold = True
        paragraph.font.color.rgb = RGBColor.from_string('1F3448')
        paragraph.alignment = PP_ALIGN.CENTER

        # Subtitle with improved styling - 固定宽度，自动换行
        subtitle_lines = slide_data.get('content', []) or []
        if subtitle_lines:
            subtitle = slide.shapes.add_textbox(Inches(1), Inches(4.2), Inches(8), Inches(1.5))
            subtitle_text_frame = subtitle.text_frame
            subtitle_text_frame.word_wrap = True  # 启用自动换行
            # 不设置auto_size，保持固定大小
            sub_paragraph = subtitle_text_frame.paragraphs[0]
            sub_paragraph.text = '\n'.join(str(item) for item in subtitle_lines[:2])
            sub_paragraph.font.size = Pt(20)
            sub_paragraph.font.color.rgb = RGBColor.from_string('3D556E')
            sub_paragraph.alignment = PP_ALIGN.CENTER

        # Page number
        page_num = slide.shapes.add_textbox(Inches(4.5), Inches(6.8), Inches(1), Inches(0.3))
        page_num_para = page_num.text_frame.paragraphs[0]
        page_num_para.text = "1"
        page_num_para.font.size = Pt(12)
        page_num_para.font.color.rgb = RGBColor.from_string('FFFFFF')
        page_num_para.alignment = PP_ALIGN.CENTER

    def _add_content_slide(self, slide, slide_data: Dict[str, Any], index: int):
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches, Pt
        from pptx.enum.text import PP_ALIGN

        theme = self._theme_palette(index)
        self._apply_slide_background(slide, theme, index)

        # Soft top label area
        header_bar = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.45), Inches(0.35), Inches(9.1), Inches(0.95))
        header_bar.fill.solid()
        header_bar.fill.fore_color.rgb = RGBColor.from_string('FFFFFF')
        header_bar.fill.transparency = 0.25
        header_bar.line.fill.background()

        # Title - 使用固定宽度文本框
        title_box = slide.shapes.add_textbox(Inches(0.75), Inches(0.48), Inches(8.7), Inches(0.8))
        title_text_frame = title_box.text_frame
        title_text_frame.word_wrap = True  # 启用自动换行
        # 不设置auto_size，保持固定大小
        title_paragraph = title_text_frame.paragraphs[0]
        title_paragraph.text = slide_data.get('title', '内容')
        title_paragraph.font.size = Pt(22)
        title_paragraph.font.bold = True
        title_paragraph.font.color.rgb = RGBColor.from_string('1E344A')
        title_paragraph.alignment = PP_ALIGN.LEFT

        # Content card over background image
        content_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(1.42), Inches(9), Inches(5.35))
        content_card.fill.solid()
        content_card.fill.fore_color.rgb = RGBColor.from_string('FFFFFF')
        content_card.fill.transparency = 0.30
        content_card.line.fill.background()

        # Content text box - 使用固定宽度文本框，启用自动换行
        content_box = slide.shapes.add_textbox(Inches(0.78), Inches(1.68), Inches(8.45), Inches(4.9))
        text_frame = content_box.text_frame
        text_frame.word_wrap = True  # 关键：启用自动换行
        # 不设置auto_size，让文本框保持固定大小，内容自动换行
        items = self._as_text_list(slide_data.get('content', []))[:8]
        bullet_font_size = 17 if len(items) <= 5 else 15

        for item_idx, item in enumerate(items):
            paragraph = text_frame.paragraphs[0] if item_idx == 0 else text_frame.add_paragraph()
            # Clean up item text
            clean_item = str(item).strip()
            if clean_item:
                paragraph.text = f'●  {clean_item}'
                paragraph.font.size = Pt(bullet_font_size)
                paragraph.font.color.rgb = RGBColor.from_string('2C3E50')
                paragraph.space_before = Pt(5)
                paragraph.space_after = Pt(2)
                paragraph.alignment = PP_ALIGN.LEFT  # 左对齐

        # Page number
        page_num = slide.shapes.add_textbox(Inches(4.5), Inches(6.8), Inches(1), Inches(0.3))
        page_num_para = page_num.text_frame.paragraphs[0]
        page_num_para.text = str(index + 1)
        page_num_para.font.size = Pt(12)
        page_num_para.font.color.rgb = RGBColor.from_string('FFFFFF')
        page_num_para.alignment = PP_ALIGN.CENTER

    def _add_summary_slide(self, slide, slide_data: Dict[str, Any], index: int):
        self._add_content_slide(slide, slide_data, index)

    def generate(self, requirement: str, output_filename: Optional[str] = None, style: str = 'default') -> Dict[str, Any]:
        log_message(f'Generating PPT for requirement: {requirement[:50]}...')
        outline = self._generate_outline(requirement)
        outline['slides'] = self._attach_interactions(
            outline.get('slides', []),
            outline.get('animations', []),
            outline.get('games', []),
        )

        if not output_filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_filename = self._safe_output_filename(outline.get('title', 'ppt'), timestamp)

        output_path = os.path.join(self.output_dir, output_filename)
        presentation = self._create_presentation(outline)
        presentation.save(str(output_path))
        self._validate_pptx(output_path)
        file_size = os.path.getsize(output_path)

        courseware_id = os.path.splitext(output_filename)[0]
        
        # Generate interactive content if games are specified
        interactive_content = []
        if outline.get('games'):
            try:
                from app.services.interactive_content_service import interactive_service
                for game in outline['games']:
                    game_topic = game.get('game', '') if isinstance(game, dict) else str(game)
                    if game_topic:
                        interactive_result = interactive_service.generate_html5_game(
                            topic=game_topic,
                            game_type='quiz',
                            difficulty='medium',
                            question_count=5,
                            courseware_id=courseware_id,
                            slide_title=game.get('slide_title', '') if isinstance(game, dict) else '',
                        )
                        interactive_content.append(interactive_result)
                        log_message(f'Generated interactive game for: {game_topic}')
            except Exception as e:
                log_message(f'Failed to generate interactive content: {e}')
        
        update_manifest(
            courseware_id,
            title=outline.get('title'),
            ppt_outline=outline,
            animations=outline.get('animations', []),
            games=outline.get('games', []),
            interactive_content=interactive_content,
            artifacts={'ppt': str(output_path)},
        )
        log_message(f'PPT generated successfully: {output_filename}')

        return {
            'success': True,
            'file_path': str(output_path),
            'file_name': output_filename,
            'file_size': file_size,
            'title': outline.get('title'),
            'subtitle': outline.get('subtitle'),
            'slide_count': len(outline.get('slides', [])),
            'target_audience': outline.get('target_audience'),
            'duration': outline.get('duration'),
            'outline': outline,
            'interactive_content': interactive_content,
        }

    def generate_from_structure(
        self,
        title: str,
        slides: List[Dict[str, Any]],
        output_filename: Optional[str] = None,
        animations: Optional[List[Dict[str, Any]]] = None,
        games: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        normalized_slides = [self._normalize_slide(slide, idx) for idx, slide in enumerate(slides)]
        title = self._derive_courseware_title(title, normalized_slides, '教学课件')
        if normalized_slides and normalized_slides[0].get('type') == 'title':
            normalized_slides[0]['title'] = title
        outline = {
            'title': title,
            'slides': self._attach_interactions(normalized_slides, [], games or []),
            'animations': [],
            'games': games or [],
        }
        if not output_filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_filename = self._safe_output_filename(title, timestamp)

        output_path = os.path.join(self.output_dir, output_filename)
        presentation = self._create_presentation(outline)
        presentation.save(str(output_path))
        self._validate_pptx(output_path)

        courseware_id = os.path.splitext(output_filename)[0]
        update_manifest(
            courseware_id,
            title=title,
            ppt_outline=outline,
            animations=outline.get('animations', []),
            games=outline.get('games', []),
            artifacts={'ppt': str(output_path)},
        )
        log_message(f'PPT generated from structure: {output_filename}')

        return {'success': True, 'file_path': str(output_path), 'file_name': output_filename, 'slide_count': len(outline['slides'])}

    @staticmethod
    def _normalize_fusion_payload(fusion_result: dict) -> dict:
        if not fusion_result:
            return {}
        inner = fusion_result.get('instruction_set')
        if isinstance(inner, dict):
            return inner
        return fusion_result

    def generate_from_fusion_result(self, fusion_result: dict) -> Dict[str, Any]:
        log_message('Generating PPT from fusion result')
        ppt_structure = fusion_result.get('ppt_structure', {})
        slides: List[Dict[str, Any]] = []

        cover = ppt_structure.get('cover', {})
        if cover:
            slides.append({'type': 'title', 'title': cover.get('title', '封面'), 'content': cover.get('elements', [])})

        toc = ppt_structure.get('table_of_contents', {})
        if toc:
            slides.append({'type': 'content', 'title': toc.get('title', '目录'), 'content': toc.get('sections', [])})

        for page in ppt_structure.get('content_pages', []) or []:
            slides.append({
                'type': 'content',
                'title': page.get('title', '内容'),
                'content': page.get('content', []),
                'notes': page.get('notes', ''),
            })

        summary = ppt_structure.get('summary', {})
        if summary:
            slides.append({'type': 'summary', 'title': summary.get('title', '总结'), 'content': summary.get('content', [])})

        title = self._derive_courseware_title(fusion_result.get('courseware_title', '未命名课件'), slides, '教学课件')
        if not slides:
            return self.generate(title)
        return self.generate_from_structure(
            title,
            slides,
            animations=fusion_result.get('animations', []),
            games=fusion_result.get('games', []),
        )

    def generate_ppt(
        self,
        instruction: str,
        content: str,
        conversation_history: list = None,
        teaching_elements: dict = None,
        fusion_result: dict = None,
        generation_meta: dict = None,
    ) -> Dict[str, Any]:
        try:
            fusion_payload = self._normalize_fusion_payload(fusion_result or {})
            if fusion_payload.get('ppt_structure'):
                result = self.generate_from_fusion_result(fusion_payload)
            elif teaching_elements:
                prompt = self._requirement_from_teaching_elements(teaching_elements, instruction)
                result = self.generate(prompt)
            elif conversation_history:
                conversation_text = '\n'.join(f"{msg.get('role', 'user')}: {msg.get('content', '')}" for msg in conversation_history)
                topic = self._derive_courseware_title(instruction, [], conversation_text)
                result = self.generate(f"课件主题：{topic}\n用户需求：{instruction}\n对话摘要：{conversation_text[-1200:]}")
            else:
                result = self.generate(instruction)

            if result.get('success'):
                courseware_id = os.path.splitext(result.get('file_name', ''))[0]
                if generation_meta:
                    update_manifest(courseware_id, generation_meta=generation_meta)
                return {'code': 0, 'data': {'courseware_id': courseware_id, 'file_path': result.get('file_path')}}
            return {'code': 500, 'message': '生成 PPT 失败'}
        except Exception as exc:
            log_message(f'Generate PPT error: {exc}')
            return {'code': 500, 'message': '生成 PPT 失败'}

    def revise_courseware(self, courseware_id: str, feedback: str, analyzer_result: Dict[str, Any], expected_revision=None) -> Dict[str, Any]:
        from app.services.courseware_editor import edit_courseware
        from app.services.courseware_store import manifest_owner
        from fastapi import HTTPException
        manifest = load_manifest(courseware_id)
        operation = analyzer_result.get('operation')
        index = analyzer_result.get('target_index')
        def transform(outline, history):
            slides = outline['slides']
            content = str(analyzer_result.get('content') or feedback)[:8000]
            if operation == 'add':
                slides.append({'type': 'content', 'title': '补充内容', 'content': [content], 'notes': ''})
            elif type(index) is int and 0 <= index < len(slides) and operation in {'delete', 'replace'}:
                if operation == 'delete': slides.pop(index)
                else: slides[index] = {**slides[index], 'content': [content]}
            else:
                raise HTTPException(422, '无法确定修改页面，请使用页面编辑')
            return outline
        updated = edit_courseware(courseware_id, manifest_owner(manifest),
            manifest.get('edit_revision', 0) if expected_revision is None else expected_revision, transform, '根据修改意见调整')
        return {'code': 0, 'data': {'courseware_id': courseware_id, 'slide_count': len(updated['ppt_outline']['slides'])}}



ppt_generator = PPTGenerator()
