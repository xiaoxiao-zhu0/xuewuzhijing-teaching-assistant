"""Capability declaration: no paid multimedia provider is configured."""
class DigitalHumanService:
    def generate_digital_human(self, text: str, avatar: str = "default"):
        return {"code": 501, "message": "当前演示不包含视频/数字人生成；可使用课堂模拟和本地互动习题。", "data": {"mode": "unavailable"}}
digital_human_service = DigitalHumanService()
