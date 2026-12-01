<template>
  <el-dialog v-model="visible" title="模型与运行" width="650px" destroy-on-close>
    <div v-loading="loading" class="model-connection">
      <p v-if="error" class="inline-alert" role="alert">{{ error }} <el-button text @click="load">重试</el-button></p>
      <template v-if="config">
        <div class="model-current"><span>当前模式</span><strong>{{ currentLabel }}</strong></div>
        <p class="model-description">{{ description }}</p>
        <el-tabs v-model="tab">
          <el-tab-pane label="免费 API" name="free">
            <section class="model-section">
              <h3>连接云端模型</h3>
              <p>无需下载模型。申请提供方的 API 令牌，在本机配置后重启即可使用。</p>
              <el-form label-position="top" class="model-command-form">
                <el-form-item label="接口提供方"><el-radio-group v-model="provider" @change="changeProvider"><el-radio-button value="modelscope">ModelScope 魔搭</el-radio-button><el-radio-button value="openrouter">OpenRouter</el-radio-button></el-radio-group></el-form-item>
                <el-form-item label="模型 ID"><el-input v-model="apiModel" aria-label="免费 API 模型 ID" :placeholder="provider === 'modelscope' ? 'Qwen/Qwen3-8B' : 'openrouter/free'" /></el-form-item>
              </el-form>
              <p class="quota-note">{{ provider === 'modelscope' ? '使用魔搭 API-Inference 的免费额度；模型、认证要求及当日额度以账号控制台为准。' : '只允许专用免费路由或 :free 模型，并限制请求的模型单价为 0。免费路由的实际模型可能变化。' }} 额度不足或限流时停止，不自动切换付费模型。</p>
              <dl><dt>密钥配置</dt><dd>{{ config.free_api_key_configured ? '服务端已配置（不在网页展示）' : '尚未配置' }}</dd></dl>
              <div class="launch-command"><code>{{ apiCommand }}</code><el-button size="small" :disabled="!validApiModel" @click="copy(apiCommand)">复制命令</el-button></div>
              <p v-if="!validApiModel" class="inline-alert">请输入有效的模型 ID；OpenRouter 须使用 openrouter/free 或 :free 模型。</p>
              <details><summary>首次接入的配置步骤</summary><ol class="setup-steps">
                <li>在 <a :href="providerLink" target="_blank" rel="noopener noreferrer">{{ provider === 'modelscope' ? '魔搭官网' : 'OpenRouter 官网' }}</a>申请账号和 API 令牌，确认当前免费额度。</li>
                <li>复制项目内的 <code>.env.free-api.example</code> 为 <code>.env.free-api</code>，私下填写 <code>FREE_API_KEY</code>。不要将令牌发到聊天或提交到仓库。</li>
                <li>停止当前项目服务，在项目目录的 PowerShell 中执行以下命令，再刷新页面。</li>
              </ol></details>
              <p class="model-footnote">命令保留当前资料目录，不会在网页内切换服务。配置文件只保存在本机，打开此面板不会调用云端模型或消耗推理额度。</p>
              <div class="ui-note">启用后，输入和对话历史会发送给接口提供方；检索原文仅在对话设置中允许外发后发送。请使用合成或脱敏资料演示。</div>
            </section>
          </el-tab-pane>
          <el-tab-pane label="本机模型（备选）" name="local">
            <section class="model-section">
              <div class="section-head"><h3>已有的本机模型服务</h3><el-button :loading="checking" @click="check">检测本机服务</el-button></div>
              <p>适用于已运行的 Ollama / LM Studio 兼容服务，此页面不会下载模型。</p>
              <dl><dt>本机服务地址</dt><dd>{{ config.local_base_url }}</dd><dt>已配置模型</dt><dd>{{ config.local_model }}</dd></dl>
              <div v-if="probe" class="ui-note" role="status"><p>{{ probe.message }}</p><small>仅读取模型列表，不发送教学资料。</small></div>
              <el-form label-position="top" class="model-command-form"><el-form-item label="下次启动使用的模型"><el-select v-model="model" filterable allow-create default-first-option aria-label="本机模型名称"><el-option v-for="name in probe?.models || []" :key="name" :label="name" :value="name" /></el-select></el-form-item></el-form>
              <div class="launch-command"><code>{{ command }}</code><el-button size="small" :disabled="!validModel" @click="copy(command)">复制命令</el-button></div>
            </section>
          </el-tab-pane>
        </el-tabs>
      </template>
    </div>
    <template #footer><el-button @click="visible = false">关闭</el-button></template>
  </el-dialog>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { API_BASE } from '../config/api'
const visible = defineModel({ type: Boolean, default: false })
const config = ref(null), loading = ref(false), checking = ref(false), error = ref(''), probe = ref(null), model = ref('')
const tab = ref('free'), provider = ref('modelscope'), apiModel = ref('Qwen/Qwen3-8B')
const currentLabel = computed(() => config.value?.mode === 'api' && config.value?.api_profile === 'free' ? '免费 API' : ({ offline: '离线演示', local: '本机大模型', api: '在线模型' }[config.value?.mode] || ''))
const description = computed(() => config.value?.mode === 'offline' ? '目前使用资料检索和教学模板，尚未启用大模型推理。' : config.value?.mode === 'local' ? '当前通过本机兼容服务生成内容。' : config.value?.api_profile === 'free' ? '当前使用云端免费额度，输入与对话历史会发送给接口提供方。' : '当前使用在线模型，可能产生费用。')
const quote = value => "'" + String(value).replaceAll("'", "''") + "'"
const validId = value => !!value.trim() && value.length <= 200 && !/[\s\x00-\x1f\x7f]/.test(value)
const validModel = computed(() => validId(model.value) && !/(?:^|[:/._-])cloud(?:$|[:/._-])/i.test(model.value))
const validApiModel = computed(() => validId(apiModel.value) && (provider.value !== 'openrouter' || apiModel.value === 'openrouter/free' || apiModel.value.endsWith(':free')))
const command = computed(() => config.value && validModel.value ? `.\u005cstart.bat --mode local --data-dir ${quote(config.value.data_directory)} --local-model ${quote(model.value.trim())} --local-base-url ${quote(config.value.local_base_url)}` : '请先填写本机模型名称')
const apiCommand = computed(() => config.value && validApiModel.value ? `.\u005cstart.bat --mode free-api --env-file .env.free-api --data-dir ${quote(config.value.data_directory)} --free-api-provider ${provider.value} --free-api-model ${quote(apiModel.value.trim())}` : '请先填写有效的免费模型 ID')
const providerLink = computed(() => provider.value === 'modelscope' ? 'https://www.modelscope.cn/docs/model-service/API-Inference/intro' : 'https://openrouter.ai/settings/keys')
const changeProvider = () => { apiModel.value = provider.value === 'openrouter' ? 'openrouter/free' : 'Qwen/Qwen3-8B' }
const load = async () => {
  loading.value = true; error.value = ''; config.value = null; probe.value = null; tab.value = 'free'
  try { config.value = (await axios.get(API_BASE + '/llm/status')).data.data; model.value = config.value.local_model; provider.value = config.value.free_api_provider || 'modelscope'; apiModel.value = config.value.free_api_model || 'Qwen/Qwen3-8B' }
  catch { error.value = '运行配置读取失败，请检查服务和登录状态。' }
  finally { loading.value = false }
}
const check = async () => {
  if (checking.value) return
  checking.value = true
  try { probe.value = (await axios.get(API_BASE + '/llm/local-models', { timeout: 12000 })).data.data }
  catch { probe.value = { message: '检测未完成，请检查项目服务后重试。', models: [] } }
  finally { checking.value = false }
}
const copy = async value => { try { await navigator.clipboard.writeText(value); ElMessage.success('启动命令已复制') } catch { ElMessage.warning('请手动复制上面的启动命令') } }
watch(visible, value => { if (value) load() })
</script>
<style scoped>
.model-current { display:flex; align-items:center; justify-content:space-between; gap:16px; font-size:13px; }
.model-current strong { font-weight:500; }
.model-description { color:var(--ui-secondary); margin:12px 0 20px; }
.model-section { padding:6px 0 14px; }
h3 { font-size:15px; font-weight:500; margin:8px 0; }
.model-section > p, .setup-steps { color:var(--ui-secondary); font-size:12px; line-height:1.8; }
.model-section .section-head { margin-bottom:10px; }
.model-section dl { display:grid; grid-template-columns:110px 1fr; gap:8px; font-size:12px; margin:16px 0; }
.model-section dt { color:var(--ui-muted); }
.model-section dd { margin:0; overflow-wrap:anywhere; }
.model-section .ui-note p { margin:0; }
.model-command-form { margin-top:16px; }
.model-command-form :deep(.el-select) { width:100%; }
.setup-steps { padding-left:20px; }
.setup-steps li { margin-bottom:8px; }
summary { cursor:pointer; color:var(--ui-secondary); font-size:12px; }
a { color:var(--ui-text); text-underline-offset:3px; }
.launch-command { display:flex; gap:12px; align-items:flex-start; background:var(--ui-surface); padding:12px; border-radius:8px; margin:14px 0; }
.launch-command code { flex:1; overflow-wrap:anywhere; white-space:pre-wrap; font:12px/1.8 Consolas,monospace; }
.model-section .model-footnote { font-size:11px; color:var(--ui-muted); }
</style>
