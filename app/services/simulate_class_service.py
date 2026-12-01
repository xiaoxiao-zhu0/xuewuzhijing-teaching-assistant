import json
import re
import uuid
from typing import Any, Dict, List

from app.database import SessionLocal
from app.models.simulate_class import SimulateClass
from app.services.courseware_store import load_manifest, update_manifest
from app.services.llm_service import llm_service


class SimulateClassService:
    ENGINEERING_TOKENS = (
        'json',
        'ppt第',
        '第0页',
        '页面结构',
        '字段',
        '课件生成指令',
        '起始标记',
        '闭合',
        '转义',
        'content_pages',
        'index',
        'title',
        '格式',
    )

    STUDENT_PROFILES = [
        {'student_id': 'student_a', 'name': '优等生代表', 'level': 'excellent', 'persona': '成绩优秀，关注原理、边界条件和迁移应用'},
        {'student_id': 'student_b', 'name': '中等生代表', 'level': 'medium', 'persona': '成绩中等，关注解题步骤和典型例题'},
        {'student_id': 'student_c', 'name': '待提升生代表', 'level': 'needs_support', 'persona': '基础薄弱，关注关键概念和课堂总结'},
    ]

    def _normalize_student_levels(self, students: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        profile_map = {item['student_id']: item for item in self.STUDENT_PROFILES}
        normalized: List[Dict[str, Any]] = []
        for student_id in ('student_a', 'student_b', 'student_c'):
            profile = profile_map[student_id]
            source = next((item for item in students if item.get('student_id') == student_id), {}) if students else {}
            normalized.append(
                {
                    **source,
                    'student_id': student_id,
                    'name': profile['name'],
                    'level': profile['level'],
                    'persona': profile['persona'],
                }
            )
        return normalized

    def _clean_slide_text(self, value: Any, max_len: int = 160) -> str:
        text = str(value or '').strip()
        text = re.sub(r'\\[nrt"]', ' ', text)
        text = re.sub(r'[\{\}\[\]"]+', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip(' ：:，,。;；')
        return text[:max_len]

    def _looks_like_engineering_feedback(self, text: str) -> bool:
        lowered = str(text or '').lower()
        return any(token in lowered for token in self.ENGINEERING_TOKENS)

    def _slide_summary(self, slides: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        summary: List[Dict[str, Any]] = []
        for index, slide in enumerate(slides):
            content = [self._clean_slide_text(item) for item in (slide.get('content') or [])[:5]]
            content = [item for item in content if item]
            summary.append(
                {
                    'index': index,
                    'title': self._clean_slide_text(slide.get('title', f'第 {index + 1} 页'), 80),
                    'content': content[:4],
                    'notes': self._clean_slide_text(slide.get('notes', ''), 120),
                }
            )
        return summary

    def _sanitize_students(self, students: List[Dict[str, Any]], slides: List[Dict[str, Any]], turn: int = 1) -> List[Dict[str, Any]]:
        slide_summary = self._slide_summary(slides)
        profiles = self._normalize_student_levels(students)
        fallback_questions = {
            'student_a': '这个概念和前面学过的方法有什么边界区别？我想知道什么时候不能这样用。',
            'student_b': '这一步我是怎么从条件判断到方法选择的？能不能再配一个同类例题？',
            'student_c': '这一页最关键要记住哪两点？我怕步骤多了会混在一起。',
        }
        fallback_suggestions = {
            'student_a': '如果追问集中在概念边界，可以补充正反例对比；疑问少的部分保持简洁。',
            'student_b': '如果步骤类提问较多，可以增加一道教师示范例题并标出每一步依据。',
            'student_c': '如果基础概念提问较多，可以把本页收束成 2-3 个记忆点，再进入练习。',
        }
        sanitized: List[Dict[str, Any]] = []
        for index, student in enumerate(profiles):
            focus = slide_summary[index % len(slide_summary)] if slide_summary else {'index': 0, 'title': '当前知识点'}
            question = self._clean_slide_text(student.get('question'), 260)
            suggestion = self._clean_slide_text(student.get('suggestion'), 260)
            if not question or self._looks_like_engineering_feedback(question):
                question = f"老师，《{focus['title']}》这里我还有点不确定，{fallback_questions.get(student['student_id'])}"
            if not suggestion or self._looks_like_engineering_feedback(suggestion):
                suggestion = fallback_suggestions.get(student['student_id'], '根据学生追问密度调整讲解详略。')
            sanitized.append(
                {
                    **student,
                    'question': question,
                    'suggestion': suggestion,
                    'focus_slide_index': int(student.get('focus_slide_index', focus['index']) or focus['index']),
                    'focus_slide_title': self._clean_slide_text(student.get('focus_slide_title') or focus['title'], 80),
                    'turn': int(student.get('turn', turn) or turn),
                }
            )
        return sanitized

    def _build_question_markers(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        markers: Dict[int, Dict[str, Any]] = {}
        for message in messages:
            if message.get('role') != 'ai' or not message.get('has_question'):
                continue
            slide_index = int(message.get('focus_slide_index', 0) or 0)
            marker = markers.setdefault(
                slide_index,
                {
                    'slide_index': slide_index,
                    'slide_title': message.get('focus_slide_title', ''),
                    'question_count': 0,
                    'student_names': [],
                },
            )
            marker['question_count'] += 1
            student_name = str(message.get('name', '') or '')
            if student_name and student_name not in marker['student_names']:
                marker['student_names'].append(student_name)
        return [markers[index] for index in sorted(markers.keys())]

    def _save_session_snapshot(self, payload: Dict[str, Any]):
        courseware_id = payload['courseware_id']
        payload['question_markers'] = self._build_question_markers(payload.get('messages', []))
        update_manifest(courseware_id, simulate_class=payload)

        db = SessionLocal()
        try:
            row = db.query(SimulateClass).filter(SimulateClass.session_id == payload['session_id']).first()
            if row:
                row.title = payload['session_title']
                row.content = json.dumps(payload, ensure_ascii=False)
                row.courseware_id = courseware_id
            else:
                row = SimulateClass(
                    session_id=payload['session_id'],
                    title=payload['session_title'],
                    content=json.dumps(payload, ensure_ascii=False),
                    courseware_id=courseware_id,
                )
                db.add(row)
            db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()

    def _fallback_students(self, slides: List[Dict[str, Any]]) -> Dict[str, Any]:
        slide_summary = self._slide_summary(slides)
        middle_slide = slide_summary[1] if len(slide_summary) > 1 else (slide_summary[0] if slide_summary else {'index': 0, 'title': '课件内容', 'content': []})
        final_slide = slide_summary[-1] if slide_summary else {'index': 0, 'title': '课堂总结', 'content': []}

        students = [
            {
                'student_id': 'student_a',
                'name': '优等生代表',
                'level': 'excellent',
                'persona': '成绩优秀，关注原理、边界条件和迁移应用',
                'has_question': True,
                'question': f"在《{middle_slide['title']}》这一页里，老师能不能再补一个为什么这样做的解释？",
                'focus_slide_index': middle_slide['index'],
                'focus_slide_title': middle_slide['title'],
                'suggestion': '可以在这一页补充原理说明或推导过程。',
                'turn': 1,
            },
            {
                'student_id': 'student_b',
                'name': '中等生代表',
                'level': 'medium',
                'persona': '成绩中等，关注解题步骤和典型例题',
                'has_question': True,
                'question': f"这部分内容我大致懂了，但《{middle_slide['title']}》如果能加一个例题，我会更容易跟上。",
                'focus_slide_index': middle_slide['index'],
                'focus_slide_title': middle_slide['title'],
                'suggestion': '建议补一个贴近课堂的例题或练习。',
                'turn': 1,
            },
            {
                'student_id': 'student_c',
                'name': '待提升生代表',
                'level': 'needs_support',
                'persona': '基础薄弱，关注关键概念和课堂总结',
                'has_question': True,
                'question': f"老师，我对《{final_slide['title']}》这一页还有点模糊，能不能再明确一下这节课最关键要记住什么？",
                'focus_slide_index': final_slide['index'],
                'focus_slide_title': final_slide['title'],
                'suggestion': '建议在结尾页增加“必须记住的 2-3 点”。',
                'turn': 1,
            },
        ]
        return {
            'session_title': '模拟课堂反馈',
            'students': students,
            'overall_feedback': [item['suggestion'] for item in students],
            'revision_advice': [item['question'] for item in students],
        }

    def _llm_students(self, manifest: Dict[str, Any], duration: int, teacher_message: str, role: str, scenario: str) -> Dict[str, Any]:
        outline = manifest.get('ppt_outline') or {}
        slides = self._slide_summary(outline.get('slides') or [])
        prompt = f"""
你要扮演三个真实课堂里的不同层次学生，基于老师给出的 PPT 课件内容进行试讲反馈。

请严格返回 JSON，对象字段必须包含：
session_title: string
students: [
  {{
    student_id: string,
    name: string,
    level: string,
    persona: string,
    has_question: boolean,
    question: string,
    focus_slide_index: number,
    focus_slide_title: string,
    suggestion: string,
    turn: number
  }}
]
overall_feedback: string[]
revision_advice: string[]

要求：
1. 必须返回三位学生，student_id 分别为 student_a、student_b、student_c。
2. 三位学生名称固定为：优等生代表、中等生代表、待提升生代表；level 分别为 excellent、medium、needs_support。
3. 三位学生的反馈视角必须符合对应层次。
4. 反馈要严格围绕 PPT 页里的具体知识点、步骤、例题或课堂任务来提问，不能空泛。
5. 学生只能表达“哪个知识点不懂、哪一步没跟上、想再看一个例题、概念边界不清”等真实课堂困惑。
6. 禁止评价 PPT 制作格式、页面结构、页码、JSON、字段、标记、转义、课件生成指令或排版问题。
7. suggestion 面向老师：根据学生提问密度决定讲解详略；提问多的知识点补定义、例题或步骤依据，提问少的部分保持简洁。
8. 有的学生可以表示“这页暂时没有疑问”，但至少两位学生要提出可用于优化讲解的具体意见。
9. focus_slide_index 从 0 开始，turn 固定为 1。

课件标题：{manifest.get('title', '未命名课件')}
课堂时长：{duration} 分钟
当前体验角色：{role}
教学场景：{scenario or '常规课堂'}
老师补充说明：{teacher_message or '无'}
PPT 页面摘要：
{json.dumps(slides, ensure_ascii=False)}
"""
        try:
            data = llm_service.generate_json(prompt)
            if isinstance(data, dict) and isinstance(data.get('students'), list) and len(data['students']) == 3:
                data['students'] = self._sanitize_students(data['students'], outline.get('slides') or [], 1)
                return data
        except Exception:
            pass
        return self._fallback_students(outline.get('slides') or [])

    def _fallback_follow_up(
        self,
        slides: List[Dict[str, Any]],
        teacher_message: str,
        students: List[Dict[str, Any]],
        next_turn: int,
    ) -> List[Dict[str, Any]]:
        slide_summary = self._slide_summary(slides)
        default_slide = slide_summary[0] if slide_summary else {'index': 0, 'title': '当前课件', 'content': []}
        prompts = {
            'student_a': '如果补充定义背后的原因或推导逻辑，我会更容易把知识串起来。',
            'student_b': '如果能配一个对应例题或应用场景，我就更容易跟上这页内容。',
            'student_c': '如果能把这一页再总结成更短的记忆点，我会更清楚要记什么。',
        }
        follow_ups: List[Dict[str, Any]] = []
        for index, profile in enumerate(students or self.STUDENT_PROFILES):
            focus_slide = slide_summary[index % len(slide_summary)] if slide_summary else default_slide
            follow_ups.append(
                {
                    'student_id': profile.get('student_id', f'student_{index + 1}'),
                    'name': profile.get('name', f'学生{index + 1}'),
                    'level': profile.get('level', 'medium'),
                    'persona': profile.get('persona', ''),
                    'has_question': True,
                    'question': f"老师刚才提到“{teacher_message[:32] or '会继续优化'}”，我还有一个小追问：{prompts.get(profile.get('student_id'), '能否再给一个更清楚的补充说明？')}",
                    'focus_slide_index': focus_slide['index'],
                    'focus_slide_title': focus_slide['title'],
                    'suggestion': prompts.get(profile.get('student_id'), '建议补充更清晰的说明。'),
                    'turn': next_turn,
                }
            )
        return follow_ups

    def _llm_follow_up(
        self,
        manifest: Dict[str, Any],
        session_payload: Dict[str, Any],
        teacher_message: str,
        duration: int,
    ) -> List[Dict[str, Any]]:
        outline = manifest.get('ppt_outline') or {}
        slides = self._slide_summary(outline.get('slides') or [])
        conversation = session_payload.get('messages', [])[-12:]
        students = session_payload.get('students') or self.STUDENT_PROFILES
        next_turn = int(session_payload.get('turn_count', 1) or 1) + 1
        prompt = f"""
你要继续扮演模拟课堂里的三位学生。老师刚刚进行了回应，请你们基于已有对话继续追问或确认。

请严格返回 JSON 数组，长度必须为 3。每个元素字段必须包含：
student_id: string
name: string
level: string
persona: string
has_question: boolean
question: string
focus_slide_index: number
focus_slide_title: string
suggestion: string
turn: number

要求：
1. student_id 固定为 student_a、student_b、student_c。
2. name 固定为：优等生代表、中等生代表、待提升生代表；level 分别为 excellent、medium、needs_support。
3. 这是多轮课堂追问，第 turn 必须为 {next_turn}。
4. 必须紧接老师刚才的话来追问，不能重复第一轮原句。
5. 追问仍然要聚焦 PPT 里的具体知识点、步骤、例题或课堂任务。
6. 禁止评价 PPT 制作格式、页面结构、页码、JSON、字段、标记、转义、课件生成指令或排版问题。
7. suggestion 面向老师：说明是否需要讲细一点、补例题、补概念边界，或保持简洁。
8. 如果某个学生已经没有问题，可以把 has_question 设为 false，但仍要给出简短回应。

课件标题：{manifest.get('title', '未命名课件')}
课堂时长：{duration} 分钟
当前体验角色：{session_payload.get('role', 'teacher')}
教学场景：{session_payload.get('scenario', '常规课堂')}
老师本轮回复：{teacher_message}
学生设定：
{json.dumps(students, ensure_ascii=False)}
PPT 页面摘要：
{json.dumps(slides, ensure_ascii=False)}
最近对话：
{json.dumps(conversation, ensure_ascii=False)}
"""
        try:
            data = llm_service.generate_json(prompt)
            if isinstance(data, list) and len(data) == 3:
                return self._sanitize_students(data, outline.get('slides') or [], next_turn)
        except Exception:
            pass
        return self._fallback_follow_up(outline.get('slides') or [], teacher_message, students, next_turn)

    def _messages_from_students(self, students: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        messages: List[Dict[str, Any]] = []
        for student in students:
            question = student.get('question') or '这部分我暂时没有疑问。'
            messages.append(
                {
                    'role': 'ai',
                    'sender': student.get('student_id', 'student_a'),
                    'name': student.get('name', '学生'),
                    'level': student.get('level', 'medium'),
                    'text': question,
                    'focus_slide_index': student.get('focus_slide_index', 0),
                    'focus_slide_title': student.get('focus_slide_title', ''),
                    'suggestion': student.get('suggestion', ''),
                    'has_question': bool(student.get('has_question', True)),
                    'turn': int(student.get('turn', 1) or 1),
                }
            )
        return messages

    def simulate_class(
        self,
        courseware_id: str,
        duration: int = 45,
        teacher_message: str = '',
        role: str = 'teacher',
        scenario: str = '',
    ) -> Dict[str, Any]:
        manifest = load_manifest(courseware_id)
        outline = manifest.get('ppt_outline') or {}
        slides = outline.get('slides') or []
        if not slides:
            return {'code': 404, 'message': '未找到可用于模拟课堂的 PPT 结构'}

        simulation = self._llm_students(manifest, duration, teacher_message, role, scenario)
        students = simulation.get('students', [])
        messages = self._messages_from_students(students)
        payload = {
            'session_id': str(uuid.uuid4()),
            'courseware_id': courseware_id,
            'session_title': simulation.get('session_title', '模拟课堂反馈'),
            'duration': duration,
            'students': students,
            'messages': messages,
            'overall_feedback': simulation.get('overall_feedback', []),
            'revision_advice': simulation.get('revision_advice', []),
            'slide_count': len(slides),
            'turn_count': 1,
            'role': role,
            'scenario': scenario,
        }

        self._save_session_snapshot(payload)
        return {'code': 0, 'data': payload}

    def continue_simulation(self, courseware_id: str, teacher_message: str, duration: int = 45, role: str = 'teacher') -> Dict[str, Any]:
        manifest = load_manifest(courseware_id)
        outline = manifest.get('ppt_outline') or {}
        slides = outline.get('slides') or []
        if not slides:
            return {'code': 404, 'message': '未找到可用于模拟课堂的 PPT 结构'}

        session_payload = manifest.get('simulate_class') or {}
        if not session_payload:
            return self.simulate_class(courseware_id, duration, teacher_message, role, '')

        teacher_text = str(teacher_message or '').strip()
        if not teacher_text:
            return {'code': 400, 'message': '老师回复不能为空'}

        new_messages = list(session_payload.get('messages', []))
        new_messages.append({'role': 'user', 'sender': 'teacher', 'name': '老师', 'text': teacher_text})
        student_turn = self._llm_follow_up(manifest, session_payload, teacher_text, duration)
        student_messages = self._messages_from_students(student_turn)
        new_messages.extend(student_messages)

        payload = dict(session_payload)
        payload['duration'] = duration
        payload['role'] = role
        payload['messages'] = new_messages
        payload['students'] = session_payload.get('students') or self.STUDENT_PROFILES
        payload['turn_count'] = int(session_payload.get('turn_count', 1) or 1) + 1
        payload['overall_feedback'] = list(session_payload.get('overall_feedback', [])) + [
            item.get('suggestion', '') for item in student_turn if item.get('suggestion')
        ]
        payload['revision_advice'] = list(session_payload.get('revision_advice', [])) + [
            item.get('question', '') for item in student_turn if item.get('question')
        ]

        self._save_session_snapshot(payload)
        return {'code': 0, 'data': payload}


simulate_class_service = SimulateClassService()
