<!-- 本实验页面由AI辅助生成 -->
<template>
  <div class="experiment-fullpage">
    <div class="back-nav">
      <el-button text @click="$emit('back')">
        <el-icon><ArrowLeft /></el-icon> 返回实验列表
      </el-button>
    </div>

    <div class="knowledge-section">
      <h2><el-icon :size="28" class="section-icon"><Switch /></el-icon>进制转换基础</h2>
      <div class="knowledge-content">
        <div class="knowledge-text">
          <h3>什么是进制？</h3>
          <p>进制是表示数字的一种方式，常用的有二进制（Base-2）、十进制（Base-10）和十六进制（Base-16）。计算机使用二进制存储和处理数据。</p>
          <h3>进制对照表</h3>
          <table class="conversion-table">
            <thead>
              <tr><th>十进制</th><th>二进制</th><th>十六进制</th></tr>
            </thead>
            <tbody>
              <tr><td>0</td><td>0000</td><td>0</td></tr>
              <tr><td>1</td><td>0001</td><td>1</td></tr>
              <tr><td>2</td><td>0010</td><td>2</td></tr>
              <tr><td>5</td><td>0101</td><td>5</td></tr>
              <tr><td>10</td><td>1010</td><td>A</td></tr>
              <tr><td>15</td><td>1111</td><td>F</td></tr>
            </tbody>
          </table>
          <h3>转换方法</h3>
          <p><strong>十进制转二进制：</strong>除2取余，逆序排列<br>
             <strong>二进制转十进制：</strong>按权展开求和<br>
             <strong>二进制转十六进制：</strong>每4位一组转换为十六进制数</p>
        </div>
        <div class="knowledge-visual">
          <h4>位权表示</h4>
          <div class="bit-weights">
            <div class="weight-row">
              <div class="weight-cell">128</div>
              <div class="weight-cell">64</div>
              <div class="weight-cell">32</div>
              <div class="weight-cell">16</div>
              <div class="weight-cell">8</div>
              <div class="weight-cell">4</div>
              <div class="weight-cell">2</div>
              <div class="weight-cell">1</div>
            </div>
            <div class="weight-row">
              <div class="bit-cell">2<sup>7</sup></div>
              <div class="bit-cell">2<sup>6</sup></div>
              <div class="bit-cell">2<sup>5</sup></div>
              <div class="bit-cell">2<sup>4</sup></div>
              <div class="bit-cell">2<sup>3</sup></div>
              <div class="bit-cell">2<sup>2</sup></div>
              <div class="bit-cell">2<sup>1</sup></div>
              <div class="bit-cell">2<sup>0</sup></div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="experiment-section">
      <h2><el-icon :size="28" class="section-icon"><Mouse /></el-icon>进制转换练习</h2>
      
      <div class="converter-tabs">
        <el-radio-group v-model="activeTab" size="large">
          <el-radio-button value="convert">进制转换器</el-radio-button>
          <el-radio-button value="practice">练习模式</el-radio-button>
          <el-radio-button value="game">挑战游戏</el-radio-button>
        </el-radio-group>
      </div>

      <!-- 进制转换器 -->
      <div v-if="activeTab === 'convert'" class="converter-panel">
        <div class="input-section">
          <div class="input-group">
            <el-input v-model="inputNumber" placeholder="输入数字" style="width: 200px;" />
            <el-select v-model="inputBase" style="width: 120px; margin-left: 10px;">
              <el-option label="二进制" value="2" />
              <el-option label="八进制" value="8" />
              <el-option label="十进制" value="10" />
              <el-option label="十六进制" value="16" />
            </el-select>
          </div>
          <el-button type="primary" @click="convertNumber" style="margin-top: 15px;">转换</el-button>
        </div>
        
        <div class="result-section" v-if="conversionResults">
          <div class="result-item">
            <span class="result-label">二进制:</span>
            <span class="result-value">{{ conversionResults.binary }}</span>
            <el-button text @click="copyToClipboard(conversionResults.binary)">复制</el-button>
          </div>
          <div class="result-item">
            <span class="result-label">八进制:</span>
            <span class="result-value">{{ conversionResults.octal }}</span>
            <el-button text @click="copyToClipboard(conversionResults.octal)">复制</el-button>
          </div>
          <div class="result-item">
            <span class="result-label">十进制:</span>
            <span class="result-value">{{ conversionResults.decimal }}</span>
            <el-button text @click="copyToClipboard(conversionResults.decimal)">复制</el-button>
          </div>
          <div class="result-item">
            <span class="result-label">十六进制:</span>
            <span class="result-value">{{ conversionResults.hexadecimal }}</span>
            <el-button text @click="copyToClipboard(conversionResults.hexadecimal)">复制</el-button>
          </div>
        </div>

        <div class="visual-conversion" v-if="conversionResults">
          <h4>可视化转换</h4>
          <div class="binary-visual">
            <div v-for="(bit, idx) in binaryDigits" :key="idx" class="bit-box" :class="{ 'bit-on': bit === '1' }">
              {{ bit }}
            </div>
          </div>
          <div class="decimal-calc">
            = {{ conversionResults.decimal }} (十进制)
          </div>
        </div>
      </div>

      <!-- 练习模式 -->
      <div v-if="activeTab === 'practice'" class="practice-panel">
        <div class="practice-settings">
          <el-select v-model="practiceFrom" placeholder="从" style="width: 120px;">
            <el-option label="二进制" value="2" />
            <el-option label="十进制" value="10" />
            <el-option label="十六进制" value="16" />
          </el-select>
          <span style="margin: 0 10px;">→</span>
          <el-select v-model="practiceTo" placeholder="到" style="width: 120px;">
            <el-option label="二进制" value="2" />
            <el-option label="十进制" value="10" />
            <el-option label="十六进制" value="16" />
          </el-select>
          <el-button type="primary" @click="generatePractice" style="margin-left: 15px;">生成题目</el-button>
        </div>

        <div class="practice-question" v-if="practiceQuestion">
          <div class="question-text">
            将 <span class="highlight">{{ practiceQuestion.value }}</span> 
            ({{ getBaseName(practiceQuestion.fromBase) }}) 
            转换为 {{ getBaseName(practiceQuestion.toBase) }}
          </div>
          <el-input v-model="practiceAnswer" placeholder="输入答案" style="width: 200px; margin-top: 15px;" />
          <el-button type="primary" @click="checkPractice" style="margin-left: 10px;">提交</el-button>
          <el-button @click="showPracticeHint">提示</el-button>
        </div>

        <div class="practice-feedback" v-if="practiceFeedback">
          <el-alert :title="practiceFeedback.message" :type="practiceFeedback.type" :closable="false" show-icon />
        </div>
      </div>

      <!-- 挑战游戏 -->
      <div v-if="activeTab === 'game'" class="game-panel">
        <div class="game-stats">
          <div class="stat-item">
            <span class="stat-label">得分</span>
            <span class="stat-value">{{ gameScore }}</span>
          </div>
          <div class="stat-item">
            <span class="stat-label">连续正确</span>
            <span class="stat-value">{{ gameStreak }}</span>
          </div>
          <div class="stat-item">
            <span class="stat-label">剩余时间</span>
            <span class="stat-value" :class="{ 'time-low': gameTimeLeft <= 10 }">{{ gameTimeLeft }}s</span>
          </div>
        </div>

        <div class="game-question" v-if="gameActive">
          <div class="question-display">
            {{ gameQuestion.value }}<sub>{{ gameQuestion.fromBase }}</sub> = ?<sub>{{ gameQuestion.toBase }}</sub>
          </div>
          <div class="answer-options">
            <el-button 
              v-for="(option, idx) in gameOptions" 
              :key="idx"
              :type="getOptionType(idx)"
              @click="selectAnswer(idx)"
              :disabled="gameAnswered"
              class="option-btn"
            >
              {{ option }}
            </el-button>
          </div>
        </div>

        <div class="game-controls" v-if="!gameActive">
          <el-button type="primary" size="large" @click="startGame">开始挑战</el-button>
        </div>

        <div class="game-result" v-if="gameResult">
          <el-alert :title="gameResult.message" :type="gameResult.type" :closable="false" show-icon />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onUnmounted } from 'vue'
import { ArrowLeft, Switch, Mouse } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const emit = defineEmits(['back', 'complete'])

const activeTab = ref('convert')
const inputNumber = ref('')
const inputBase = ref('10')
const conversionResults = ref(null)

const convertNumber = () => {
  if (!inputNumber.value) return
  
  try {
    const decimal = parseInt(inputNumber.value, parseInt(inputBase.value))
    if (isNaN(decimal)) {
      ElMessage.error('请输入有效的数字')
      return
    }
    
    conversionResults.value = {
      binary: decimal.toString(2),
      octal: decimal.toString(8),
      decimal: decimal.toString(10),
      hexadecimal: decimal.toString(16).toUpperCase()
    }
    emit('complete')
  } catch (e) {
    ElMessage.error('转换失败，请检查输入')
  }
}

const binaryDigits = computed(() => {
  if (!conversionResults.value) return []
  return conversionResults.value.binary.padStart(8, '0').split('')
})

const copyToClipboard = (text) => {
  navigator.clipboard.writeText(text)
  ElMessage.success('已复制到剪贴板')
}

// 练习模式
const practiceFrom = ref('10')
const practiceTo = ref('2')
const practiceQuestion = ref(null)
const practiceAnswer = ref('')
const practiceFeedback = ref(null)

const getBaseName = (base) => {
  const names = { '2': '二进制', '8': '八进制', '10': '十进制', '16': '十六进制' }
  return names[base] || base
}

const generatePractice = () => {
  const maxValues = { '2': 255, '8': 511, '10': 255, '16': 255 }
  const value = Math.floor(Math.random() * maxValues[practiceFrom.value])
  
  practiceQuestion.value = {
    value: value.toString(parseInt(practiceFrom.value)).toUpperCase(),
    fromBase: practiceFrom.value,
    toBase: practiceTo.value,
    correctAnswer: value.toString(parseInt(practiceTo.value)).toUpperCase()
  }
  practiceAnswer.value = ''
  practiceFeedback.value = null
}

const checkPractice = () => {
  if (!practiceAnswer.value) return
  
  const userAnswer = practiceAnswer.value.trim().toUpperCase()
  const correct = userAnswer === practiceQuestion.value.correctAnswer
  
  practiceFeedback.value = {
    type: correct ? 'success' : 'error',
    message: correct ? '回答正确！' : `回答错误，正确答案是 ${practiceQuestion.value.correctAnswer}`
  }
  
  if (correct) emit('complete')
}

const showPracticeHint = () => {
  if (!practiceQuestion.value) return
  const decimal = parseInt(practiceQuestion.value.value, parseInt(practiceQuestion.value.fromBase))
  ElMessage.info(`提示: 十进制值为 ${decimal}`)
}

// 游戏模式
const gameScore = ref(0)
const gameStreak = ref(0)
const gameTimeLeft = ref(60)
const gameActive = ref(false)
const gameQuestion = ref(null)
const gameOptions = ref([])
const gameAnswered = ref(false)
const gameResult = ref(null)
const selectedOption = ref(-1)
let gameTimer = null

const startGame = () => {
  gameScore.value = 0
  gameStreak.value = 0
  gameTimeLeft.value = 60
  gameActive.value = true
  gameAnswered.value = false
  gameResult.value = null
  generateGameQuestion()
  
  gameTimer = setInterval(() => {
    gameTimeLeft.value--
    if (gameTimeLeft.value <= 0) {
      endGame()
    }
  }, 1000)
}

const generateGameQuestion = () => {
  const bases = [2, 10, 16]
  const fromBase = bases[Math.floor(Math.random() * bases.length)]
  let toBase = bases[Math.floor(Math.random() * bases.length)]
  while (toBase === fromBase) {
    toBase = bases[Math.floor(Math.random() * bases.length)]
  }
  
  const value = Math.floor(Math.random() * 200) + 1
  const correctAnswer = value.toString(toBase).toUpperCase()
  
  gameQuestion.value = {
    value: value.toString(fromBase).toUpperCase(),
    fromBase,
    toBase
  }
  
  // 生成选项
  const options = [correctAnswer]
  while (options.length < 4) {
    const offset = Math.floor(Math.random() * 20) - 10
    const wrongValue = Math.max(1, value + offset)
    const wrongAnswer = wrongValue.toString(toBase).toUpperCase()
    if (!options.includes(wrongAnswer)) {
      options.push(wrongAnswer)
    }
  }
  gameOptions.value = options.sort(() => Math.random() - 0.5)
  gameAnswered.value = false
  selectedOption.value = -1
}

const selectAnswer = (idx) => {
  if (gameAnswered.value) return
  
  gameAnswered.value = true
  selectedOption.value = idx
  
  const decimalValue = parseInt(gameQuestion.value.value, gameQuestion.value.fromBase)
  const correctAnswer = decimalValue.toString(gameQuestion.value.toBase).toUpperCase()
  const isCorrect = gameOptions.value[idx] === correctAnswer
  
  if (isCorrect) {
    gameScore.value += 10 + gameStreak.value * 2
    gameStreak.value++
    gameResult.value = { type: 'success', message: '回答正确！' }
    emit('complete')
    setTimeout(() => {
      gameResult.value = null
      generateGameQuestion()
    }, 1500)
  } else {
    gameStreak.value = 0
    gameResult.value = { type: 'error', message: `回答错误，正确答案是 ${correctAnswer}` }
    setTimeout(() => {
      gameResult.value = null
      generateGameQuestion()
    }, 2000)
  }
}

const getOptionType = (idx) => {
  if (!gameAnswered.value) return ''
  const decimalValue = parseInt(gameQuestion.value.value, gameQuestion.value.fromBase)
  const correctAnswer = decimalValue.toString(gameQuestion.value.toBase).toUpperCase()
  
  if (gameOptions.value[idx] === correctAnswer) return 'success'
  if (idx === selectedOption.value) return 'danger'
  return ''
}

const endGame = () => {
  clearInterval(gameTimer)
  gameActive.value = false
  ElMessage.success(`游戏结束！最终得分: ${gameScore.value}`)
}

onUnmounted(() => {
  if (gameTimer) clearInterval(gameTimer)
})
</script>

<style scoped>
.experiment-fullpage { max-width: 1200px; margin: 0 auto; }
.back-nav { margin-bottom: 20px; }
.knowledge-section { background: white; border-radius: 16px; padding: 30px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.knowledge-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.section-icon { color: #22c55e; }
.knowledge-content { display: grid; grid-template-columns: 2fr 1fr; gap: 30px; }
.knowledge-text h3 { font-size: 16px; color: #22c55e; margin: 20px 0 10px; }
.knowledge-text h3:first-child { margin-top: 0; }
.knowledge-text p { font-size: 14px; color: #64748b; line-height: 1.8; margin-bottom: 15px; }
.conversion-table { width: 100%; border-collapse: collapse; margin: 15px 0; }
.conversion-table th, .conversion-table td { padding: 8px; text-align: center; border: 1px solid #e2e8f0; }
.conversion-table th { background: #f8fafc; font-weight: 600; }
.knowledge-visual { background: #f8fafc; border-radius: 12px; padding: 20px; }
.knowledge-visual h4 { font-size: 14px; color: #1e293b; margin-bottom: 15px; text-align: center; }
.bit-weights { display: flex; flex-direction: column; gap: 10px; }
.weight-row { display: flex; justify-content: center; gap: 5px; }
.weight-cell { width: 45px; height: 35px; background: #22c55e; color: white; display: flex; align-items: center; justify-content: center; border-radius: 4px; font-size: 12px; font-weight: bold; }
.bit-cell { width: 45px; text-align: center; font-size: 11px; color: #64748b; }
.experiment-section { background: white; border-radius: 16px; padding: 30px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.experiment-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.converter-tabs { display: flex; justify-content: center; margin-bottom: 30px; }
.converter-panel { background: #f8fafc; border-radius: 12px; padding: 30px; }
.input-section { text-align: center; margin-bottom: 30px; }
.input-group { display: flex; justify-content: center; align-items: center; }
.result-section { background: white; border-radius: 8px; padding: 20px; margin-bottom: 30px; }
.result-item { display: flex; align-items: center; padding: 12px 0; border-bottom: 1px solid #e2e8f0; }
.result-item:last-child { border-bottom: none; }
.result-label { width: 100px; color: #64748b; font-weight: 500; }
.result-value { flex: 1; font-family: monospace; font-size: 16px; color: #1e293b; }
.visual-conversion { background: white; border-radius: 8px; padding: 20px; text-align: center; }
.visual-conversion h4 { margin-bottom: 15px; color: #1e293b; }
.binary-visual { display: flex; justify-content: center; gap: 8px; margin-bottom: 15px; }
.bit-box { width: 40px; height: 50px; background: #e2e8f0; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 18px; transition: all 0.3s; }
.bit-box.bit-on { background: #22c55e; color: white; }
.decimal-calc { font-size: 18px; color: #22c55e; font-weight: bold; }
.practice-panel { background: #f8fafc; border-radius: 12px; padding: 30px; }
.practice-settings { display: flex; align-items: center; justify-content: center; margin-bottom: 30px; }
.practice-question { text-align: center; padding: 30px; background: white; border-radius: 8px; }
.question-text { font-size: 18px; color: #1e293b; }
.question-text .highlight { color: #22c55e; font-weight: bold; font-size: 24px; }
.practice-feedback { margin-top: 20px; }
.game-panel { background: #f8fafc; border-radius: 12px; padding: 30px; }
.game-stats { display: flex; justify-content: center; gap: 40px; margin-bottom: 30px; }
.stat-item { text-align: center; }
.stat-label { display: block; font-size: 12px; color: #64748b; margin-bottom: 5px; }
.stat-value { font-size: 28px; font-weight: bold; color: #22c55e; }
.stat-value.time-low { color: #ef4444; animation: pulse 1s infinite; }
.game-question { text-align: center; }
.question-display { font-size: 36px; color: #1e293b; margin-bottom: 30px; }
.question-display sub { font-size: 16px; color: #64748b; }
.answer-options { display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; max-width: 400px; margin: 0 auto; }
.option-btn { height: 60px; font-size: 18px; }
.game-controls { text-align: center; padding: 50px; }
.game-result { margin-top: 20px; }
@media (max-width: 1200px) {
  .knowledge-content { grid-template-columns: 1fr; }
  .input-group { flex-direction: column; gap: 10px; }
  .game-stats { gap: 20px; }
}
</style>
