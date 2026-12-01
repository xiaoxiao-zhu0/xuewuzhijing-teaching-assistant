"""Capability declaration: no paid multimedia provider is configured."""
class AnimationService:
    def generate_animation(self, prompt: str, duration: int = 10):
        return {"code": 501, "message": "当前演示不包含视频/数字人生成；可使用课堂模拟和本地互动习题。", "data": {"mode": "unavailable"}}
animation_service = AnimationService()
