<template>
  <div :class="['avatar-wrapper', size, sender]">
    <!-- AI Avatar - 精致机器人 -->
    <div v-if="sender === 'ai'" class="avatar-icon ai">
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
        <!-- 外圈装饰 -->
        <circle cx="32" cy="32" r="30" stroke="currentColor" stroke-width="1" stroke-dasharray="4 2" opacity="0.3"/>
        
        <!-- 天线 -->
        <line x1="32" y1="8" x2="32" y2="4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
        <circle cx="32" cy="3" r="2.5" stroke="currentColor" stroke-width="2" fill="none"/>
        <circle cx="32" cy="3" r="1" fill="currentColor"/>
        
        <!-- 头部外框 -->
        <rect x="18" y="10" width="28" height="22" rx="6" stroke="currentColor" stroke-width="2.5" fill="none"/>
        
        <!-- 屏幕/面部区域 -->
        <rect x="21" y="13" width="22" height="16" rx="3" stroke="currentColor" stroke-width="1.5" fill="none" opacity="0.6"/>
        
        <!-- 眼睛 -->
        <ellipse cx="26" cy="20" rx="3" ry="4" fill="currentColor"/>
        <ellipse cx="38" cy="20" rx="3" ry="4" fill="currentColor"/>
        
        <!-- 眼睛高光 -->
        <circle cx="27" cy="18" r="1.5" fill="white"/>
        <circle cx="39" cy="18" r="1.5" fill="white"/>
        
        <!-- 嘴巴 -->
        <path d="M26 28 Q32 32 38 28" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/>
        
        <!-- 耳朵/连接件 -->
        <rect x="14" y="16" width="4" height="8" rx="1" stroke="currentColor" stroke-width="1.5" fill="none"/>
        <rect x="46" y="16" width="4" height="8" rx="1" stroke="currentColor" stroke-width="1.5" fill="none"/>
        
        <!-- 颈部 -->
        <rect x="28" y="32" width="8" height="4" stroke="currentColor" stroke-width="2" fill="none"/>
        
        <!-- 身体 -->
        <path d="M20 36 L20 52 Q20 56 24 56 L40 56 Q44 56 44 52 L44 36" stroke="currentColor" stroke-width="2.5" fill="none"/>
        
        <!-- 胸前屏幕 -->
        <rect x="26" y="40" width="12" height="10" rx="2" stroke="currentColor" stroke-width="1.5" fill="none"/>
        
        <!-- 屏幕内波形 -->
        <path d="M28 45 L30 43 L32 47 L34 43 L36 45" stroke="currentColor" stroke-width="1" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
        
        <!-- 手臂 -->
        <path d="M20 40 Q14 44 12 50" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/>
        <circle cx="12" cy="51" r="2.5" stroke="currentColor" stroke-width="1.5" fill="none"/>
        
        <path d="M44 40 Q50 44 52 50" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/>
        <circle cx="52" cy="51" r="2.5" stroke="currentColor" stroke-width="1.5" fill="none"/>
        
        <!-- 底座 -->
        <ellipse cx="32" cy="60" rx="10" ry="3" stroke="currentColor" stroke-width="2" fill="none"/>
      </svg>
    </div>
    
    <!-- User Avatar - 精致人物 -->
    <div v-else class="avatar-icon user">
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
        <!-- 外圈装饰 -->
        <circle cx="32" cy="32" r="30" stroke="currentColor" stroke-width="1" stroke-dasharray="3 3" opacity="0.3"/>
        
        <!-- 头发 - 更有层次感 -->
        <path d="M18 22 Q16 14 24 10 Q32 6 40 10 Q48 14 46 22" stroke="currentColor" stroke-width="2.5" fill="none" stroke-linecap="round"/>
        <path d="M18 22 Q20 18 24 16 Q32 12 40 16 Q44 18 46 22" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" opacity="0.6"/>
        
        <!-- 脸部轮廓 -->
        <ellipse cx="32" cy="26" rx="12" ry="14" stroke="currentColor" stroke-width="2" fill="none"/>
        
        <!-- 耳朵 -->
        <ellipse cx="20" cy="26" rx="2" ry="4" stroke="currentColor" stroke-width="1.5" fill="none"/>
        <ellipse cx="44" cy="26" rx="2" ry="4" stroke="currentColor" stroke-width="1.5" fill="none"/>
        
        <!-- 眉毛 -->
        <path d="M23 21 Q26 19 29 21" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round"/>
        <path d="M35 21 Q38 19 41 21" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round"/>
        
        <!-- 眼睛 -->
        <ellipse cx="26" cy="24" rx="3" ry="3.5" stroke="currentColor" stroke-width="1.5" fill="none"/>
        <circle cx="26" cy="24" r="1.5" fill="currentColor"/>
        <circle cx="26.5" cy="23.5" r="0.8" fill="white"/>
        
        <ellipse cx="38" cy="24" rx="3" ry="3.5" stroke="currentColor" stroke-width="1.5" fill="none"/>
        <circle cx="38" cy="24" r="1.5" fill="currentColor"/>
        <circle cx="38.5" cy="23.5" r="0.8" fill="white"/>
        
        <!-- 鼻子 -->
        <path d="M32 26 L31 30 L33 30" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
        
        <!-- 嘴巴 - 微笑 -->
        <path d="M26 33 Q32 37 38 33" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/>
        
        <!-- 脸颊红晕 -->
        <ellipse cx="22" cy="30" rx="2" ry="1.5" fill="currentColor" opacity="0.2"/>
        <ellipse cx="42" cy="30" rx="2" ry="1.5" fill="currentColor" opacity="0.2"/>
        
        <!-- 脖子 -->
        <rect x="28" y="38" width="8" height="6" stroke="currentColor" stroke-width="1.5" fill="none"/>
        
        <!-- 衣领 -->
        <path d="M24 44 Q32 40 40 44" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/>
        <path d="M28 44 L32 48 L36 44" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
        
        <!-- 肩膀和上身 -->
        <path d="M16 56 Q16 48 24 46 Q32 44 40 46 Q48 48 48 56" stroke="currentColor" stroke-width="2.5" fill="none" stroke-linecap="round"/>
        
        <!-- 衣服细节 - 领带/装饰 -->
        <path d="M30 48 L32 54 L34 48" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="32" cy="50" r="1" fill="currentColor"/>
      </svg>
    </div>
    
    <span v-if="showLabel" class="avatar-label">{{ sender === 'ai' ? 'AI助手' : '我' }}</span>
  </div>
</template>

<script setup>
defineProps({
  sender: {
    type: String,
    required: true,
    validator: (value) => ['ai', 'user'].includes(value)
  },
  size: {
    type: String,
    default: 'medium',
    validator: (value) => ['small', 'medium', 'large'].includes(value)
  },
  showLabel: {
    type: Boolean,
    default: false
  }
})
</script>

<style scoped>
.avatar-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.avatar-icon {
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.3s ease;
  border: 2px solid;
  background: white;
  position: relative;
  overflow: hidden;
}

.avatar-icon::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(135deg, rgba(255,255,255,0.8) 0%, rgba(255,255,255,0) 50%);
  border-radius: 50%;
  pointer-events: none;
}

.avatar-icon svg {
  width: 75%;
  height: 75%;
  z-index: 1;
}

/* AI Avatar - 蓝紫色调 */
.avatar-icon.ai {
  color: #6366f1;
  border-color: #c7d2fe;
  box-shadow: 
    0 4px 12px rgba(99, 102, 241, 0.15),
    inset 0 2px 4px rgba(255, 255, 255, 0.8);
}

.avatar-icon.ai:hover {
  background: linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%);
  transform: scale(1.08);
  box-shadow: 
    0 8px 25px rgba(99, 102, 241, 0.3),
    inset 0 2px 4px rgba(255, 255, 255, 0.9);
}

/* User Avatar - 青绿色调 */
.avatar-icon.user {
  color: #059669;
  border-color: #a7f3d0;
  box-shadow: 
    0 4px 12px rgba(5, 150, 105, 0.15),
    inset 0 2px 4px rgba(255, 255, 255, 0.8);
}

.avatar-icon.user:hover {
  background: linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%);
  transform: scale(1.08);
  box-shadow: 
    0 8px 25px rgba(5, 150, 105, 0.3),
    inset 0 2px 4px rgba(255, 255, 255, 0.9);
}

/* 尺寸变体 */
.small .avatar-icon {
  width: 40px;
  height: 40px;
}

.medium .avatar-icon {
  width: 52px;
  height: 52px;
}

.large .avatar-icon {
  width: 72px;
  height: 72px;
}

.avatar-label {
  font-size: 12px;
  color: #6b7280;
  font-weight: 500;
  white-space: nowrap;
}
</style>
