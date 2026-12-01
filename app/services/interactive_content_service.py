from pathlib import Path
import uuid
from fastapi import HTTPException
from app.storage import contained_path
from app.config import UPLOAD_DIR
from app.services.file_parse_service import _safe_scope
"""Interactive Content Service - Generate HTML5 games and interactive elements."""

import json
import os
import re
import shutil
from html import escape
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.config import COURSEWARE_DIR
from app.services.courseware_store import load_manifest, update_manifest
from app.services.llm_service import llm_service

LOG_FILE = os.path.join(os.path.dirname(__file__), 'interactive_content.log')


def log_message(message: str):
    # Full prompts and model output are intentionally not written to disk.
    return None


def script_json(value):
    """JSON data cannot terminate a script element, including in exported HTML."""
    return json.dumps(value, ensure_ascii=False).replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')


class InteractiveContentService:
    """Service for generating interactive educational content."""
    
    def __init__(self):
        self.output_dir = os.path.join(COURSEWARE_DIR, 'interactive')
        os.makedirs(self.output_dir, exist_ok=True)
        log_message(f'Interactive Content Service initialized. Output dir: {self.output_dir}')

    def _register_to_courseware(
        self,
        courseware_id: Optional[str],
        entry: Dict[str, Any],
    ) -> None:
        """Attach generated interactive content to a courseware manifest."""
        if not courseware_id:
            return

        filepath = entry.get('filepath')
        filename = entry.get('filename') or os.path.basename(filepath or '')
        if not filepath or not os.path.exists(filepath):
            return

        manifest = load_manifest(courseware_id)
        interactive_items = manifest.get('interactive_content', [])
        if not isinstance(interactive_items, list):
            interactive_items = []

        interactive_items.append(entry)

        artifacts = {
            f"interactive_{entry.get('type', 'asset')}_{len(interactive_items)}": filepath
        }

        updates: Dict[str, Any] = {
            'interactive_content': interactive_items,
            'artifacts': artifacts,
        }

        if entry.get('type') == 'html5_animation':
            animations = manifest.get('animations', []) or []
            animations.append(
                {
                    'slide_title': entry.get('slide_title', ''),
                    'animation': f"HTML 动画：{filename}",
                    'purpose': f"打开 {entry.get('url', '')} 进行演示",
                }
            )
            updates['animations'] = animations

        if entry.get('type') == 'html5_game':
            games = manifest.get('games', []) or []
            games.append(
                {
                    'slide_title': entry.get('slide_title', ''),
                    'game': f"HTML 互动习题：{filename}",
                    'purpose': f"打开 {entry.get('url', '')} 进行互动",
                }
            )
            updates['games'] = games

        update_manifest(courseware_id, **updates)

    def attach_existing_asset(
        self,
        courseware_id: str,
        file_path: str,
        asset_type: str = 'html',
        topic: str = '',
        slide_title: str = '',
        *, username: str,
    ) -> Dict[str, Any]:
        """Attach an existing html/gif/mp4 file to courseware export and preview."""
        source_path = str(contained_path(Path(UPLOAD_DIR) / "chat" / _safe_scope(username), file_path))
        if not os.path.exists(source_path):
            return {'code': 404, 'message': '文件不存在'}

        filename = os.path.basename(source_path)
        ext = os.path.splitext(filename)[1].lower()
        normalized_type = (asset_type or ext.lstrip('.')).lower()

        if normalized_type not in {'html', 'gif', 'mp4'} or ext != '.' + normalized_type:
            return {'code': 400, 'message': '仅支持 html/gif/mp4 资源'}

        target_filename = uuid.uuid4().hex + ext
        target_path = os.path.join(self.output_dir, target_filename)
        if os.path.abspath(os.path.dirname(source_path)) != os.path.abspath(self.output_dir):
            stem, suffix = os.path.splitext(filename)
            counter = 1
            while os.path.exists(target_path):
                target_filename = f"{stem}_{counter}{suffix}"
                target_path = os.path.join(self.output_dir, target_filename)
                counter += 1
            shutil.copy2(source_path, target_path)
        else:
            target_path = source_path

        item = {
            'success': True,
            'type': f'asset_{normalized_type}',
            'topic': topic,
            'courseware_id': courseware_id,
            'slide_title': slide_title,
            'filename': target_filename,
            'filepath': target_path,
            'url': f'/interactive/{target_filename}',
        }

        # For non-html assets, keep direct trace in animations/games as notes.
        if normalized_type in {'gif', 'mp4'}:
            item['preview_note'] = f'可在 PPT 中插入本地文件：{target_filename}'

        self._register_to_courseware(courseware_id, item)
        return {'code': 0, 'data': item}

    def _clean_text(self, value: Any, max_len: int = 160) -> str:
        text = str(value or '').strip()
        text = re.sub(r'\\[nrt"]', ' ', text)
        text = re.sub(r'[\{\}\[\]"]+', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip(' ：:，,。;；')
        return text[:max_len]

    def _extract_courseware_context(
        self,
        courseware_id: Optional[str],
        topic: str,
        slide_title: str = '',
    ) -> Dict[str, Any]:
        if not courseware_id:
            return {
                'courseware_title': self._clean_text(topic, 60) or '当前课件',
                'slides': [],
                'context_text': '暂无课件结构，只能围绕用户当前主题生成。',
            }

        manifest = load_manifest(courseware_id)
        outline = manifest.get('ppt_outline') or {}
        courseware_title = (
            self._clean_text(manifest.get('title'), 60)
            or self._clean_text(outline.get('title'), 60)
            or self._clean_text(topic, 60)
            or '当前课件'
        )
        slides: List[Dict[str, Any]] = []
        for index, slide in enumerate(outline.get('slides') or []):
            if not isinstance(slide, dict):
                continue
            title = self._clean_text(slide.get('title') or f'第 {index + 1} 页', 80)
            raw_content = slide.get('content') or slide.get('points') or slide.get('bullets') or []
            if isinstance(raw_content, dict):
                raw_content = [f'{key}：{val}' for key, val in raw_content.items()]
            if not isinstance(raw_content, list):
                raw_content = [raw_content]
            content = [self._clean_text(item, 180) for item in raw_content]
            content = [item for item in content if item][:6]
            notes = self._clean_text(slide.get('notes'), 180)
            slides.append({'index': index, 'title': title, 'content': content, 'notes': notes})

        query = self._clean_text(slide_title or topic, 80)
        selected: List[Dict[str, Any]] = []
        if query:
            selected = [
                slide for slide in slides
                if query in slide.get('title', '') or slide.get('title', '') in query
            ]
        if not selected:
            selected = [slide for slide in slides if slide.get('content')][:4]
        if not selected:
            selected = slides[:4]

        return {
            'courseware_title': courseware_title,
            'slides': selected,
            'context_text': json.dumps(selected, ensure_ascii=False),
        }
    
    def generate_html5_game(
        self,
        topic: str,
        game_type: str = 'quiz',
        difficulty: str = 'medium',
        question_count: int = 5,
        courseware_id: Optional[str] = None,
        slide_title: str = ''
    ) -> Dict[str, Any]:
        """Generate an HTML5 educational game.
        
        Args:
            topic: The educational topic for the game
            game_type: Type of game (quiz, matching, memory, puzzle)
            difficulty: Difficulty level (easy, medium, hard)
            question_count: Number of questions/items
            
        Returns:
            Dictionary containing game HTML, metadata, and file path
        """
        courseware_context = self._extract_courseware_context(courseware_id, topic, slide_title)
        topic = courseware_context.get('courseware_title') or topic
        log_message(f'Generating HTML5 game: type={game_type}, topic={topic}, courseware={courseware_id or ""}')
        
        # Generate game content using LLM
        game_content = self._generate_game_content(topic, game_type, difficulty, question_count, courseware_context)
        
        # Generate HTML5 game code
        html_content = self._create_html5_game(game_content, game_type)
        
        # Save to file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        safe_topic = ''.join(char for char in topic if char.isalnum() or char in ' -_')[:20]
        filename = f'game_{game_type}_{safe_topic}_{timestamp}_{uuid.uuid4().hex[:8]}.html'
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        log_message(f'HTML5 game saved: {filename}')
        
        result = {
            'success': True,
            'type': 'html5_game',
            'game_type': game_type,
            'topic': topic,
            'difficulty': difficulty,
            'courseware_id': courseware_id or '',
            'slide_title': slide_title,
            'filename': filename,
            'filepath': filepath,
            'url': f'/interactive/{filename}',
            'content': game_content,
            'html_preview': html_content[:500] + '...' if len(html_content) > 500 else html_content
        }
        self._register_to_courseware(courseware_id, result)
        return result
    
    def _generate_game_content(
        self,
        topic: str,
        game_type: str,
        difficulty: str,
        question_count: int,
        courseware_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Generate game content using LLM."""
        context = courseware_context or {}
        slides = context.get('slides') or []
        context_text = context.get('context_text') or '暂无 PPT 页面摘要。'
        courseware_title = context.get('courseware_title') or topic
        system_prompt = f"""你是教育互动习题设计师。请基于当前 PPT 课件内容设计一个{game_type}类型的互动习题。
        PPT课件标题：{courseware_title}
        难度：{difficulty}
        题目数量：{question_count}

        出题约束：
        1. 每道题必须来自下方 PPT 页面摘要中的具体知识点、步骤、例题或课堂任务，不能生成与 PPT 无关的通用题。
        2. 不要评价 PPT 格式、页码、JSON、字段、课件生成指令或页面结构。
        3. 题干要像课堂互动题，优先考查学生是否理解某个概念、步骤、易错点或应用场景。
        4. 选项必须有且只有一个正确答案，错误选项要贴近学生常见误解。
        5. hint 需要指出这道题对应的 PPT 页标题或关键依据。

        PPT页面摘要：
        {context_text}
        
        请返回JSON格式：
        {{
            "title": "互动习题标题",
            "description": "游戏说明",
            "instructions": "操作说明",
            "items": [
                {{
                    "question": "问题/提示",
                    "answer": "正确答案",
                    "options": ["选项1", "选项2", "选项3", "选项4"],
                    "hint": "提示信息"
                }}
            ],
            "feedback": {{
                "correct": "答对时的鼓励语",
                "incorrect": "答错时的提示语",
                "completion": "完成游戏后的总结语"
            }}
        }}"""
        
        try:
            result = llm_service.generate_json(system_prompt)
            if isinstance(result, dict) and 'items' in result:
                return result
        except Exception as e:
            log_message(f'LLM game content generation failed: {e}')
        
        # Fallback content
        fallback_items: List[Dict[str, Any]] = []
        for slide in slides[:max(1, min(question_count, 5))]:
            slide_heading = slide.get('title') or topic
            points = [item for item in (slide.get('content') or []) if item]
            point = points[0] if points else slide_heading
            answer = point[:72]
            fallback_items.append(
                {
                    'question': f'根据《{slide_heading}》这一页，下面哪一项最符合本页强调的学习重点？',
                    'answer': answer,
                    'options': [
                        answer,
                        '只需要记住结论，不需要说明条件和依据',
                        '遇到同类问题时可以跳过审题直接套用答案',
                        '课堂互动只用于活跃气氛，不用于检查理解',
                    ],
                    'hint': f'回看《{slide_heading}》中的核心表述。',
                }
            )
        if not fallback_items:
            fallback_items = [
                {
                    'question': f'围绕《{courseware_title}》，学习时最应该关注什么？',
                    'answer': '理解核心概念、方法步骤和适用场景',
                    'options': ['理解核心概念、方法步骤和适用场景', '只背页面标题', '只关注课件格式', '跳过例题直接做难题'],
                    'hint': '结合课件标题和课堂学习目标作答。',
                }
            ]
        return {
            'title': f'{courseware_title}互动习题',
            'description': f'根据《{courseware_title}》课件内容检测课堂理解。',
            'instructions': '选择正确答案，完成所有题目',
            'items': fallback_items,
            'feedback': {
                'correct': '答对了！继续加油！',
                'incorrect': '再想想，你可以的！',
                'completion': '恭喜你完成挑战！'
            }
        }
    
    def _create_html5_game(self, content: Dict[str, Any], game_type: str) -> str:
        """Create HTML5 game code."""
        if game_type == 'quiz':
            return self._create_quiz_game_html(content)
        elif game_type == 'matching':
            return self._create_matching_game_html(content)
        elif game_type == 'memory':
            return self._create_memory_game_html(content)
        else:
            return self._create_quiz_game_html(content)
    
    def _create_quiz_game_html(self, content: Dict[str, Any]) -> str:
        """Create a quiz game HTML."""
        items = content.get('items', [])
        items_json = script_json(items)
        
        html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{escape(str(content.get('title', '知识问答')))}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }}
        .game-container {{
            background: white;
            border-radius: 20px;
            padding: 30px;
            max-width: 600px;
            width: 100%;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
        }}
        .game-header {{
            text-align: center;
            margin-bottom: 25px;
        }}
        .game-title {{
            font-size: 28px;
            color: #333;
            margin-bottom: 10px;
        }}
        .game-description {{
            color: #666;
            font-size: 14px;
        }}
        .progress-bar {{
            height: 8px;
            background: #e0e0e0;
            border-radius: 4px;
            margin-bottom: 20px;
            overflow: hidden;
        }}
        .progress-fill {{
            height: 100%;
            background: linear-gradient(90deg, #667eea, #764ba2);
            border-radius: 4px;
            transition: width 0.3s ease;
        }}
        .question-container {{
            margin-bottom: 20px;
        }}
        .question {{
            font-size: 18px;
            color: #333;
            margin-bottom: 15px;
            line-height: 1.6;
        }}
        .question-number {{
            color: #667eea;
            font-weight: bold;
        }}
        .options {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        .option {{
            padding: 15px 20px;
            border: 2px solid #e0e0e0;
            border-radius: 12px;
            cursor: pointer;
            transition: all 0.3s ease;
            background: white;
            font-size: 15px;
        }}
        .option:hover {{
            border-color: #667eea;
            background: #f8f9ff;
        }}
        .option.correct {{
            border-color: #4caf50;
            background: #e8f5e9;
        }}
        .option.incorrect {{
            border-color: #f44336;
            background: #ffebee;
        }}
        .option.disabled {{
            pointer-events: none;
            opacity: 0.7;
        }}
        .feedback {{
            padding: 15px;
            border-radius: 10px;
            margin-top: 15px;
            text-align: center;
            font-weight: bold;
            display: none;
        }}
        .feedback.correct {{
            background: #e8f5e9;
            color: #2e7d32;
            display: block;
        }}
        .feedback.incorrect {{
            background: #ffebee;
            color: #c62828;
            display: block;
        }}
        .hint {{
            background: #fff3e0;
            color: #e65100;
            padding: 10px 15px;
            border-radius: 8px;
            margin-top: 10px;
            font-size: 13px;
            display: none;
        }}
        .hint.show {{ display: block; }}
        .controls {{
            display: flex;
            justify-content: space-between;
            margin-top: 20px;
        }}
        .btn {{
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
            transition: all 0.3s ease;
        }}
        .btn-primary {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }}
        .btn-primary:hover {{
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
        }}
        .btn-secondary {{
            background: #f5f5f5;
            color: #666;
        }}
        .btn-secondary:hover {{
            background: #e0e0e0;
        }}
        .btn:disabled {{
            opacity: 0.5;
            cursor: not-allowed;
        }}
        .result-container {{
            text-align: center;
            display: none;
        }}
        .result-container.show {{ display: block; }}
        .score {{
            font-size: 48px;
            font-weight: bold;
            color: #667eea;
            margin: 20px 0;
        }}
        .result-message {{
            font-size: 18px;
            color: #666;
            margin-bottom: 20px;
        }}
        .stats {{
            display: flex;
            justify-content: center;
            gap: 30px;
            margin: 20px 0;
        }}
        .stat {{
            text-align: center;
        }}
        .stat-value {{
            font-size: 24px;
            font-weight: bold;
            color: #333;
        }}
        .stat-label {{
            font-size: 12px;
            color: #999;
        }}
    </style>
</head>
<body>
    <div class="game-container">
        <div class="game-header">
            <h1 class="game-title">{escape(str(content.get('title', '知识问答')))}</h1>
            <p class="game-description">{escape(str(content.get('description', '')))}</p>
        </div>
        
        <div class="progress-bar">
            <div class="progress-fill" id="progressBar" style="width: 0%"></div>
        </div>
        
        <div id="gameArea">
            <div class="question-container">
                <div class="question" id="questionText"></div>
                <div class="options" id="optionsContainer"></div>
                <div class="feedback" id="feedback"></div>
                <div class="hint" id="hint"></div>
            </div>
            
            <div class="controls">
                <button class="btn btn-secondary" id="hintBtn" onclick="showHint()">提示</button>
                <button class="btn btn-primary" id="nextBtn" onclick="nextQuestion()" disabled>下一题</button>
            </div>
        </div>
        
        <div class="result-container" id="resultArea">
            <div class="score" id="finalScore">0%</div>
            <div class="result-message" id="resultMessage"></div>
            <div class="stats">
                <div class="stat">
                    <div class="stat-value" id="correctCount">0</div>
                    <div class="stat-label">答对</div>
                </div>
                <div class="stat">
                    <div class="stat-value" id="totalCount">0</div>
                    <div class="stat-label">总题数</div>
                </div>
            </div>
            <button class="btn btn-primary" onclick="restartGame()">重新开始</button>
        </div>
    </div>

    <script>
        const gameData = {items_json};
        const feedback = {script_json(content.get('feedback', {}))};
        
        let currentQuestion = 0;
        let score = 0;
        let answered = false;
        
        function loadQuestion() {{
            answered = false;
            const question = gameData[currentQuestion];
            const questionText = document.getElementById('questionText');
            questionText.textContent = `问题 ${{currentQuestion + 1}}/${{gameData.length}}：${{question.question}}`;
            
            const optionsContainer = document.getElementById('optionsContainer');
            optionsContainer.innerHTML = '';
            
            question.options.forEach((option, index) => {{
                const btn = document.createElement('div');
                btn.className = 'option';
                btn.textContent = option;
                btn.onclick = () => selectAnswer(index);
                optionsContainer.appendChild(btn);
            }});
            
            document.getElementById('feedback').className = 'feedback';
            document.getElementById('feedback').textContent = '';
            document.getElementById('hint').className = 'hint';
            document.getElementById('hint').textContent = question.hint || '';
            document.getElementById('nextBtn').disabled = true;
            document.getElementById('hintBtn').disabled = false;
            
            updateProgress();
        }}
        
        function selectAnswer(index) {{
            if (answered) return;
            answered = true;
            
            const question = gameData[currentQuestion];
            const options = document.querySelectorAll('.option');
            const correctIndex = question.options.indexOf(question.answer);
            
            options.forEach((opt, i) => {{
                opt.classList.add('disabled');
                if (i === correctIndex) {{
                    opt.classList.add('correct');
                }} else if (i === index && i !== correctIndex) {{
                    opt.classList.add('incorrect');
                }}
            }});
            
            const feedbackEl = document.getElementById('feedback');
            if (index === correctIndex) {{
                score++;
                feedbackEl.textContent = feedback.correct || '答对了！';
                feedbackEl.className = 'feedback correct';
            }} else {{
                feedbackEl.textContent = feedback.incorrect || '答错了，正确答案是：' + question.answer;
                feedbackEl.className = 'feedback incorrect';
            }}
            
            document.getElementById('nextBtn').disabled = false;
            document.getElementById('hintBtn').disabled = true;
        }}
        
        function showHint() {{
            document.getElementById('hint').classList.add('show');
        }}
        
        function nextQuestion() {{
            currentQuestion++;
            if (currentQuestion < gameData.length) {{
                loadQuestion();
            }} else {{
                showResults();
            }}
        }}
        
        function showResults() {{
            document.getElementById('gameArea').style.display = 'none';
            document.getElementById('resultArea').classList.add('show');
            
            const percentage = Math.round((score / gameData.length) * 100);
            document.getElementById('finalScore').textContent = percentage + '%';
            document.getElementById('correctCount').textContent = score;
            document.getElementById('totalCount').textContent = gameData.length;
            document.getElementById('resultMessage').textContent = 
                feedback.completion || '恭喜你完成挑战！';
        }}
        
        function restartGame() {{
            currentQuestion = 0;
            score = 0;
            answered = false;
            document.getElementById('gameArea').style.display = 'block';
            document.getElementById('resultArea').classList.remove('show');
            loadQuestion();
        }}
        
        function updateProgress() {{
            const progress = ((currentQuestion + 1) / gameData.length) * 100;
            document.getElementById('progressBar').style.width = progress + '%';
        }}
        
        // Start game
        loadQuestion();
    </script>
</body>
</html>'''
        return html
    
    def _create_matching_game_html(self, content: Dict[str, Any]) -> str:
        """Create a matching game HTML."""
        # Simplified matching game
        return self._create_quiz_game_html(content)
    
    def _create_memory_game_html(self, content: Dict[str, Any]) -> str:
        """Create a memory game HTML."""
        # Simplified memory game
        return self._create_quiz_game_html(content)
    
    def generate_animation_html(
        self,
        topic: str,
        animation_type: str = 'demo',
        duration: int = 10,
        courseware_id: Optional[str] = None,
        slide_title: str = ''
    ) -> Dict[str, Any]:
        """Generate an HTML5 animation for educational demonstration.
        
        Args:
            topic: The educational topic
            animation_type: Type of animation (demo, simulation, visualization)
            duration: Animation duration in seconds
            
        Returns:
            Dictionary containing animation HTML and metadata
        """
        log_message(f'Generating HTML5 animation: type={animation_type}, topic={topic}')
        
        # Generate animation content
        animation_content = self._generate_animation_content(topic, animation_type)
        
        # Create HTML5 animation
        html_content = self._create_animation_html(animation_content, animation_type)
        
        # Save to file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        safe_topic = ''.join(char for char in topic if char.isalnum() or char in ' -_')[:20]
        filename = f'anim_{animation_type}_{safe_topic}_{timestamp}.html'
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        log_message(f'HTML5 animation saved: {filename}')
        
        result = {
            'success': True,
            'type': 'html5_animation',
            'animation_type': animation_type,
            'topic': topic,
            'duration': duration,
            'courseware_id': courseware_id or '',
            'slide_title': slide_title,
            'filename': filename,
            'filepath': filepath,
            'url': f'/interactive/{filename}',
            'content': animation_content
        }
        self._register_to_courseware(courseware_id, result)
        return result
    
    def _generate_animation_content(self, topic: str, animation_type: str) -> Dict[str, Any]:
        """Generate animation content using LLM."""
        system_prompt = f"""你是教育动画设计师。请为"{topic}"设计一个{animation_type}类型的动画演示。
        
        请返回JSON格式：
        {{
            "title": "动画标题",
            "description": "动画说明",
            "steps": [
                {{
                    "title": "步骤标题",
                    "content": "步骤内容描述",
                    "visual": "视觉元素描述",
                    "duration": 2
                }}
            ],
            "elements": [
                {{
                    "type": "shape/text/chart",
                    "label": "元素标签",
                    "properties": {{}}
                }}
            ]
        }}"""
        
        try:
            result = llm_service.generate_json(system_prompt)
            if isinstance(result, dict):
                return result
        except Exception as e:
            log_message(f'LLM animation content generation failed: {e}')
        
        # Fallback content
        return {
            'title': f'{topic}动画演示',
            'description': f'通过动画理解{topic}的概念',
            'steps': [
                {'title': '步骤1', 'content': '介绍基本概念', 'visual': '显示核心元素', 'duration': 2},
                {'title': '步骤2', 'content': '展示工作原理', 'visual': '动态演示过程', 'duration': 3},
                {'title': '步骤3', 'content': '总结要点', 'visual': '显示结论', 'duration': 2}
            ],
            'elements': []
        }
    
    def _create_animation_html(self, content: Dict[str, Any], animation_type: str) -> str:
        """Create HTML5 animation code."""
        steps = content.get('steps', [])
        steps_json = script_json(steps)
        
        html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{escape(str(content.get('title', '动画演示')))}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }}
        .anim-container {{
            background: white;
            border-radius: 20px;
            padding: 30px;
            max-width: 800px;
            width: 100%;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
        }}
        .anim-header {{
            text-align: center;
            margin-bottom: 25px;
        }}
        .anim-title {{
            font-size: 24px;
            color: #333;
            margin-bottom: 10px;
        }}
        .anim-description {{
            color: #666;
            font-size: 14px;
        }}
        .stage {{
            background: #f8f9ff;
            border-radius: 15px;
            height: 300px;
            display: flex;
            justify-content: center;
            align-items: center;
            margin-bottom: 20px;
            position: relative;
            overflow: hidden;
        }}
        .stage-content {{
            text-align: center;
            padding: 20px;
        }}
        .stage-title {{
            font-size: 20px;
            color: #667eea;
            margin-bottom: 10px;
        }}
        .stage-text {{
            font-size: 16px;
            color: #666;
        }}
        .progress-container {{
            margin-bottom: 20px;
        }}
        .progress-bar {{
            height: 8px;
            background: #e0e0e0;
            border-radius: 4px;
            overflow: hidden;
        }}
        .progress-fill {{
            height: 100%;
            background: linear-gradient(90deg, #667eea, #764ba2);
            border-radius: 4px;
            transition: width 0.5s ease;
        }}
        .step-indicators {{
            display: flex;
            justify-content: center;
            gap: 10px;
            margin-top: 10px;
        }}
        .step-dot {{
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #e0e0e0;
            transition: all 0.3s ease;
        }}
        .step-dot.active {{
            background: #667eea;
            transform: scale(1.2);
        }}
        .step-dot.completed {{
            background: #4caf50;
        }}
        .controls {{
            display: flex;
            justify-content: center;
            gap: 15px;
        }}
        .btn {{
            padding: 12px 30px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
            transition: all 0.3s ease;
        }}
        .btn-primary {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }}
        .btn-primary:hover {{
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
        }}
        .btn-secondary {{
            background: #f5f5f5;
            color: #666;
        }}
        .btn:disabled {{
            opacity: 0.5;
            cursor: not-allowed;
        }}
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(20px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        .animate-in {{
            animation: fadeIn 0.5s ease;
        }}
    </style>
</head>
<body>
    <div class="anim-container">
        <div class="anim-header">
            <h1 class="anim-title">{escape(str(content.get('title', '动画演示')))}</h1>
            <p class="anim-description">{escape(str(content.get('description', '')))}</p>
        </div>
        
        <div class="stage">
            <div class="stage-content" id="stageContent">
                <div class="stage-title" id="stepTitle"></div>
                <div class="stage-text" id="stepText"></div>
            </div>
        </div>
        
        <div class="progress-container">
            <div class="progress-bar">
                <div class="progress-fill" id="progressBar" style="width: 0%"></div>
            </div>
            <div class="step-indicators" id="stepIndicators"></div>
        </div>
        
        <div class="controls">
            <button class="btn btn-secondary" id="prevBtn" onclick="prevStep()" disabled>上一步</button>
            <button class="btn btn-primary" id="playBtn" onclick="togglePlay()">播放</button>
            <button class="btn btn-secondary" id="nextBtn" onclick="nextStep()">下一步</button>
        </div>
    </div>

    <script>
        const steps = {steps_json};
        let currentStep = 0;
        let isPlaying = false;
        let playInterval = null;
        
        function init() {{
            createStepIndicators();
            showStep(0);
        }}
        
        function createStepIndicators() {{
            const container = document.getElementById('stepIndicators');
            container.innerHTML = '';
            steps.forEach((_, index) => {{
                const dot = document.createElement('div');
                dot.className = 'step-dot';
                dot.id = `dot-${{index}}`;
                container.appendChild(dot);
            }});
        }}
        
        function showStep(index) {{
            currentStep = index;
            const step = steps[index];
            
            const content = document.getElementById('stageContent');
            content.classList.remove('animate-in');
            void content.offsetWidth; // Trigger reflow
            content.classList.add('animate-in');
            
            document.getElementById('stepTitle').textContent = step.title;
            document.getElementById('stepText').textContent = step.content;
            
            updateProgress();
            updateButtons();
            updateIndicators();
        }}
        
        function updateProgress() {{
            const progress = ((currentStep + 1) / steps.length) * 100;
            document.getElementById('progressBar').style.width = progress + '%';
        }}
        
        function updateButtons() {{
            document.getElementById('prevBtn').disabled = currentStep === 0;
            document.getElementById('nextBtn').disabled = currentStep === steps.length - 1;
        }}
        
        function updateIndicators() {{
            steps.forEach((_, index) => {{
                const dot = document.getElementById(`dot-${{index}}`);
                dot.classList.remove('active', 'completed');
                if (index === currentStep) {{
                    dot.classList.add('active');
                }} else if (index < currentStep) {{
                    dot.classList.add('completed');
                }}
            }});
        }}
        
        function nextStep() {{
            if (currentStep < steps.length - 1) {{
                showStep(currentStep + 1);
            }}
        }}
        
        function prevStep() {{
            if (currentStep > 0) {{
                showStep(currentStep - 1);
            }}
        }}
        
        function togglePlay() {{
            if (isPlaying) {{
                pause();
            }} else {{
                play();
            }}
        }}
        
        function play() {{
            isPlaying = true;
            document.getElementById('playBtn').textContent = '暂停';
            
            playInterval = setInterval(() => {{
                if (currentStep < steps.length - 1) {{
                    nextStep();
                }} else {{
                    pause();
                    currentStep = 0;
                    showStep(0);
                }}
            }}, (steps[currentStep].duration || 2) * 1000);
        }}
        
        function pause() {{
            isPlaying = false;
            document.getElementById('playBtn').textContent = '播放';
            if (playInterval) {{
                clearInterval(playInterval);
                playInterval = null;
            }}
        }}
        
        // Initialize
        init();
    </script>
</body>
</html>'''
        return html

    def generate_gif_from_html(self, html_filepath: str, duration: int = 5) -> Dict[str, Any]:
        """Convert HTML animation to GIF (requires external tools).
        
        For now, returns a placeholder with instructions.
        Full implementation would use selenium + pillow.
        """
        log_message(f'GIF generation requested for: {html_filepath}')
        
        # Placeholder implementation
        return {
            'success': True,
            'type': 'gif',
            'status': 'placeholder',
            'message': 'GIF generation requires additional setup (selenium + pillow)',
            'html_source': html_filepath,
            'note': 'To implement: Use selenium to capture HTML frames, then use pillow to create GIF'
        }

    def generate_mp4_from_html(self, html_filepath: str, duration: int = 10) -> Dict[str, Any]:
        """Convert HTML animation to MP4 (requires external tools).
        
        For now, returns a placeholder with instructions.
        Full implementation would use selenium + moviepy.
        """
        log_message(f'MP4 generation requested for: {html_filepath}')
        
        # Placeholder implementation
        return {
            'success': True,
            'type': 'mp4',
            'status': 'placeholder',
            'message': 'MP4 generation requires additional setup (selenium + moviepy/ffmpeg)',
            'html_source': html_filepath,
            'note': 'To implement: Use selenium to capture HTML frames, then use moviepy to create MP4'
        }

    def get_interactive_content_for_ppt(
        self,
        topic: str,
        content_type: str = 'quiz',
        courseware_id: Optional[str] = None,
        slide_title: str = '',
    ) -> Dict[str, Any]:
        """Generate interactive content suitable for embedding in PPT.
        
        Returns content that can be:
        1. Embedded as HTML object in PPT
        2. Linked as external file
        3. Converted to GIF/MP4 for insertion
        
        Args:
            topic: Educational topic
            content_type: Type of content (quiz, game)
            
        Returns:
            Dictionary with all content formats
        """
        log_message(f'Generating interactive content for PPT: {content_type}, {topic}')
        
        result = {
            'topic': topic,
            'content_type': content_type,
            'formats': {}
        }
        
        # Animation generation is intentionally disabled.
        if content_type not in ['quiz', 'game']:
            raise ValueError('仅支持生成互动习题（quiz/game），不再支持动画生成。')

        html_result = self.generate_html5_game(
            topic,
            game_type='quiz',
            courseware_id=courseware_id,
            slide_title=slide_title,
        )
        
        result['formats']['html5'] = html_result
        
        # Placeholder for other formats
        result['formats']['gif'] = {
            'status': 'not_generated',
            'message': 'Use generate_gif_from_html() with the HTML file path'
        }
        result['formats']['mp4'] = {
            'status': 'not_generated',
            'message': 'Use generate_mp4_from_html() with the HTML file path'
        }
        
        # PPT embedding instructions
        result['ppt_integration'] = {
            'method': 'hyperlink',
            'instructions': [
                '1. 在PPT中插入"操作按钮"或形状',
                '2. 右键选择"超链接"',
                '3. 链接到生成的HTML文件路径',
                '4. 放映时点击即可打开互动内容'
            ],
            'alternative_methods': [
                {
                    'method': 'web_viewer',
                    'description': '使用PowerPoint的Web Viewer插件嵌入HTML5内容',
                    'note': '需要安装Web Viewer插件'
                },
                {
                    'method': 'object_embedding',
                    'description': '将HTML文件作为对象嵌入PPT',
                    'note': '在插入菜单中选择"对象" -> "由文件创建"'
                }
            ]
        }
        
        return result


# Global service instance
interactive_service = InteractiveContentService()
