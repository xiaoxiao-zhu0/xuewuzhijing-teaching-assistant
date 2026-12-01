"""Quota-based cloud inference with fixed official endpoints and no paid fallback."""
from dataclasses import dataclass, field
import re


class FreeAPIError(RuntimeError):
    """Only deliberate, credential-free messages may reach the client."""


@dataclass(frozen=True)
class FreeAPISettings:
    provider: str
    model: str
    api_key: str = field(repr=False)

    @property
    def base_url(self):
        endpoints = {'modelscope': 'https://api-inference.modelscope.cn/v1',
                     'openrouter': 'https://openrouter.ai/api/v1'}
        if self.provider not in endpoints:
            raise FreeAPIError('请选择已支持的免费接口：ModelScope 或 OpenRouter')
        return endpoints[self.provider]

    def validate(self):
        self.base_url
        if not self.api_key.strip():
            raise FreeAPIError('尚未配置免费 API 密钥，请在本机 .env.free-api 中设置 FREE_API_KEY 后重启')
        if (not self.model or len(self.model) > 200 or
                re.search(r'[\s\x00-\x1f\x7f]', self.model)):
            raise FreeAPIError('免费 API 的模型名称无效')
        if self.provider == 'openrouter' and not (self.model == 'openrouter/free' or self.model.endswith(':free')):
            raise FreeAPIError('OpenRouter 免费模式只允许 openrouter/free 或带 :free 的模型，不会切换至付费模型')
        return self

    def extras(self):
        if self.provider == 'openrouter':
            return {'provider': {'max_price': {'prompt': 0, 'completion': 0}}}
        # Qwen3 on ModelScope supports a non-thinking response for interactive use.
        return {'enable_thinking': False} if self.model.startswith('Qwen/Qwen3') else {}


def provider_error(status: int) -> FreeAPIError:
    if status in {401, 403}:
        return FreeAPIError('免费 API 鉴权或权限校验失败，请在提供方检查令牌、账号认证和模型权限')
    if status in {402, 429}:
        return FreeAPIError('免费额度、并发或速率限制已触发；本次已停止，不会转用付费模型，请稍后重试或返回离线演示')
    if status == 404:
        return FreeAPIError('该免费模型当前不可用，请在提供方模型页面核对模型 ID')
    return FreeAPIError('免费 API 服务暂未完成请求，请稍后重试；没有自动切换提供方')
