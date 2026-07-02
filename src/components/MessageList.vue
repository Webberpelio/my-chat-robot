<template>
  <div class="message-list" ref="messageListRef">
    <div
      v-for="(message, index) in displayedMessages"
      :key="message.id"
      :ref="el => setMessageRef(el, getMessageOriginalIndex(message))"
      class="message-item"
      :class="[message.role, { 'is-match': isMessageMatch(index), 'is-active-match': isActiveMatch(index) }]"
    >
      <div class="message-avatar">
        {{ message.role === 'user' ? '我' : 'AI' }}
      </div>
      <div class="message-content">
        <div class="message-text" v-html="highlightContent(message.content)"></div>
        <div class="message-footer">
          <span class="message-time">{{ formatTime(message.timestamp) }}</span>
          <div class="message-actions">
            <button
              class="copy-btn"
              :title="getCopyState(message.id) === 'success' ? '已复制!' : '复制'"
              :class="{ 'copy-success': getCopyState(message.id) === 'success' }"
              @click="copyMessage(message)"
            >
              <!-- 成功状态：绿色对勾 -->
              <svg v-if="getCopyState(message.id) === 'success'" width="14" height="14" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M20 6L9 17l-5-5" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
              <!-- 默认状态：文件纸张图标 -->
              <svg v-else width="14" height="14" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M14 2H6C4.9 2 4 2.9 4 4V20C4 21.1 4.9 22 6 22H18C19.1 22 20 21.1 20 20V8L14 2Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                <path d="M14 2V8H20" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                <path d="M8 13H16" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                <path d="M8 17H13" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </button>
          </div>
        </div>
      </div>
    </div>
    
    <div v-if="isGenerating && hasEmptyAssistantMessage" class="message-item assistant">
      <div class="message-avatar">AI</div>
      <div class="message-content">
        <div v-if="currentThinking.length > 0" class="thinking-container">
          <div class="thinking-header">
            <span class="thinking-brain">🧠</span>
            <span class="thinking-title">思考中</span>
          </div>
          <div class="thinking-steps">
            <div
              v-for="(step, index) in currentThinking"
              :key="index"
              class="thinking-step"
              :style="{ animationDelay: `${index * 0.1}s` }"
            >
              <span class="step-bullet">
                <span class="step-number">{{ index + 1 }}</span>
              </span>
              <span class="step-text">{{ step }}</span>
            </div>
          </div>
          <div v-if="showWaitingIndicator" class="waiting-indicator">
            <span class="waiting-text">等待响应</span>
            <span class="waiting-dots">
              <span>.</span><span>.</span><span>.</span>
            </span>
          </div>
        </div>
        <div v-else class="typing-indicator">
          <span></span>
          <span></span>
          <span></span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick, computed } from 'vue'
import type { Message } from '@/stores/chat'

const props = defineProps<{
  messages: Message[]
  isGenerating: boolean
  searchKeyword?: string
  useRegex?: boolean
  searchResults?: number[]
  currentMatchIndex?: number
}>()

const messageListRef = ref<HTMLElement>()
const messageRefs = new Map<number, HTMLElement>()
const copyStates = ref<Map<string, 'success' | 'error' | 'idle'>>(new Map())

const displayedMessages = computed(() => {
  return props.messages.filter(m => m.content.trim() !== '')
})

function getCopyState(messageId: string): 'success' | 'error' | 'idle' {
  return copyStates.value.get(messageId) || 'idle'
}

function setMessageRef(el: any, originalIndex: number) {
  if (el) {
    messageRefs.set(originalIndex, el as HTMLElement)
  }
}

function getMessageOriginalIndex(message: Message): number {
  return props.messages.indexOf(message)
}

function isActiveMatch(displayedIndex: number): boolean {
  if (!props.searchKeyword?.trim() || !props.searchResults || (props.currentMatchIndex ?? -1) < 0) {
    return false
  }
  const message = displayedMessages.value[displayedIndex]
  if (!message) return false
  const originalIndex = props.messages.indexOf(message)
  return props.searchResults[props.currentMatchIndex!] === originalIndex
}

function escapeHtml(text: string): string {
  const div = document.createElement('div')
  div.textContent = text
  return div.innerHTML
}

function highlightContent(content: string): string {
  const keyword = props.searchKeyword?.trim()
  if (!keyword) {
    return escapeHtml(content)
  }

  const escaped = escapeHtml(content)
  
  try {
    if (props.useRegex) {
      const regex = new RegExp(`(${keyword})`, 'gi')
      return escaped.replace(regex, '<mark class="highlight">$1</mark>')
    } else {
      const escapedKeyword = keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
      const regex = new RegExp(`(${escapedKeyword})`, 'gi')
      return escaped.replace(regex, '<mark class="highlight">$1</mark>')
    }
  } catch (e) {
    return escaped
  }
}

function isMessageMatch(displayedIndex: number): boolean {
  if (!props.searchKeyword?.trim() || !props.searchResults) {
    return false
  }
  
  const message = displayedMessages.value[displayedIndex]
  if (!message) return false
  
  const originalIndex = props.messages.indexOf(message)
  return props.searchResults.includes(originalIndex)
}

const hasEmptyAssistantMessage = computed(() => {
  return props.messages.some(m => m.role === 'assistant' && m.content.trim() === '')
})

const currentThinking = computed(() => {
  const lastMessage = props.messages[props.messages.length - 1]
  return lastMessage?.role === 'assistant' && lastMessage.thinking ? lastMessage.thinking : []
})

const showWaitingIndicator = computed(() => {
  return props.isGenerating && currentThinking.value.length > 0
})

watch(() => props.messages, () => {
  nextTick(() => {
    if (messageListRef.value) {
      messageListRef.value.scrollTop = messageListRef.value.scrollHeight
    }
  })
}, { deep: true })

function formatTime(timestamp: number): string {
  const date = new Date(timestamp)
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

async function copyMessage(message: Message): Promise<void> {
  try {
    await navigator.clipboard.writeText(message.content)
    copyStates.value.set(message.id, 'success')
    setTimeout(() => {
      copyStates.value.delete(message.id)
    }, 1500)
  } catch (err) {
    // Fallback for older browsers
    try {
      const textarea = document.createElement('textarea')
      textarea.value = message.content
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      document.body.removeChild(textarea)
      copyStates.value.set(message.id, 'success')
      setTimeout(() => {
        copyStates.value.delete(message.id)
      }, 1500)
    } catch (e) {
      console.error('复制失败:', e)
    }
  }
}

function scrollToMatch(resultIndex: number) {
  if (resultIndex < 0 || !props.searchResults || !messageListRef.value) return
  const originalIndex = props.searchResults[resultIndex]
  if (originalIndex === undefined) return
  const el = messageRefs.get(originalIndex)
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }
}

defineExpose({ scrollToMatch })
</script>

<style scoped>
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}

.message-item {
  display: flex;
  margin-bottom: 20px;
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.message-item.user {
  flex-direction: row-reverse;
}

.message-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--accent-primary);
  color: var(--text-inverse);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: bold;
  flex-shrink: 0;
}

.message-item.assistant .message-avatar {
  background: var(--ai-accent);
}

.message-content {
  max-width: 70%;
  margin: 0 12px;
}

.message-text {
  padding: 12px 16px;
  border-radius: 12px;
  background: var(--message-bg-ai);
  color: var(--message-text-ai);
  line-height: 1.6;
  word-wrap: break-word;
  white-space: pre-wrap;
  transition: background-color 0.3s ease, color 0.3s ease;
}

.message-item.user .message-text {
  background: var(--message-bg-user);
  color: var(--message-text-user);
}

.message-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 6px;
  gap: 8px;
}

.message-time {
  font-size: 12px;
  color: var(--text-muted);
  transition: color 0.3s ease;
}

.message-actions {
  display: flex;
  gap: 4px;
}

.copy-btn {
  background: transparent;
  border: 1px solid transparent;
  color: var(--text-muted);
  padding: 2px 4px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  line-height: 1;
}

.copy-btn:hover {
  color: var(--accent-primary);
  background: rgba(66, 133, 244, 0.08);
}

.copy-btn.copy-success {
  color: #4caf50;
  animation: copySuccess 0.3s ease;
}

@keyframes copySuccess {
  0% {
    transform: scale(1);
  }
  50% {
    transform: scale(1.2);
  }
  100% {
    transform: scale(1);
  }
}

.message-item.user .message-footer {
  flex-direction: row-reverse;
}

.typing-indicator {
  display: flex;
  gap: 4px;
  padding: 12px 16px;
  background: var(--message-bg-ai);
  border-radius: 12px;
  transition: background-color 0.3s ease;
}

.typing-indicator span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--text-muted);
  animation: bounce 1.4s infinite ease-in-out;
}

.typing-indicator span:nth-child(1) {
  animation-delay: -0.32s;
}

.typing-indicator span:nth-child(2) {
  animation-delay: -0.16s;
}

@keyframes bounce {
  0%, 80%, 100% {
    transform: scale(0);
  }
  40% {
    transform: scale(1);
  }
}

.thinking-container {
  padding: 12px 16px;
  background: var(--thinking-bg);
  border-radius: 12px;
  border: 1px solid var(--thinking-border);
  min-width: 280px;
  box-shadow: var(--shadow-sm);
  transition: background-color 0.3s ease, border-color 0.3s ease;
}

.thinking-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px dashed var(--thinking-border);
}

.thinking-brain {
  font-size: 20px;
  animation: brainPulse 2s ease-in-out infinite;
}

@keyframes brainPulse {
  0%, 100% {
    transform: scale(1);
  }
  50% {
    transform: scale(1.1);
  }
}

.thinking-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--thinking-title);
  letter-spacing: 0.5px;
  transition: color 0.3s ease;
}

.thinking-steps {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.thinking-step {
  display: flex;
  align-items: center;
  gap: 8px;
  animation: stepFadeIn 0.3s ease-out forwards;
  opacity: 0;
}

@keyframes stepFadeIn {
  from {
    opacity: 0;
    transform: translateX(-10px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

.step-bullet {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--accent-gradient);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.step-number {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-inverse);
}

.step-text {
  font-size: 13px;
  color: var(--thinking-text);
  line-height: 1.5;
  flex: 1;
  transition: color 0.3s ease;
}

.waiting-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
  padding-top: 8px;
  border-top: 1px dashed var(--thinking-border);
}

.waiting-text {
  font-size: 13px;
  color: var(--text-secondary);
  transition: color 0.3s ease;
}

.waiting-dots {
  display: inline-flex;
  gap: 2px;
}

.waiting-dots span {
  font-size: 18px;
  font-weight: bold;
  color: var(--accent-primary);
  animation: dotBounce 1.4s infinite ease-in-out both;
}

.waiting-dots span:nth-child(1) {
  animation-delay: -0.32s;
}

.waiting-dots span:nth-child(2) {
  animation-delay: -0.16s;
}

.waiting-dots span:nth-child(3) {
  animation-delay: 0s;
}

@keyframes dotBounce {
  0%, 80%, 100% {
    transform: scale(0);
    opacity: 0.5;
  }
  40% {
    transform: scale(1);
    opacity: 1;
  }
}

.step-cursor {
  font-size: 16px;
  color: var(--text-muted);
  animation: cursorBlink 1s infinite;
}

@keyframes cursorBlink {
  0%, 50% {
    opacity: 1;
  }
  51%, 100% {
    opacity: 0;
  }
}

@keyframes pulse {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}

@keyframes fadeInOut {
  from {
    opacity: 0;
    transform: translateY(-5px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.message-item.is-match {
  position: relative;
  animation: matchPulse 1.5s ease-out;
}

.message-item.is-match::before {
  content: '';
  position: absolute;
  left: -12px;
  top: 50%;
  transform: translateY(-50%);
  width: 4px;
  height: 60%;
  background: var(--accent-primary);
  border-radius: 2px;
  animation: matchBar 1s ease-out;
}

@keyframes matchPulse {
  0% {
    transform: scale(0.98);
  }
  50% {
    transform: scale(1.01);
  }
  100% {
    transform: scale(1);
  }
}

@keyframes matchBar {
  0% {
    opacity: 0;
    height: 0%;
  }
  100% {
    opacity: 1;
    height: 60%;
  }
}

.message-text :deep(.highlight) {
  background: linear-gradient(120deg, #ffd93d 0%, #ffeb3b 100%);
  color: #333;
  padding: 1px 4px;
  border-radius: 3px;
  font-weight: 500;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.1);
}

.dark .message-text :deep(.highlight) {
  background: linear-gradient(120deg, #ff9800 0%, #ffc107 100%);
  color: #1a1a1a;
}

.message-item.is-active-match {
  background: rgba(66, 133, 244, 0.08);
  border-radius: 12px;
  animation: activeMatchPulse 1s ease-out;
  transition: background-color 0.3s ease;
}

.message-item.is-active-match::before {
  background: var(--accent-primary) !important;
  box-shadow: 0 0 8px var(--accent-primary);
  height: 80% !important;
  animation: activeMatchBar 0.6s ease-out;
}

.message-item.is-active-match .message-text {
  box-shadow: 0 4px 12px rgba(66, 133, 244, 0.15);
}

@keyframes activeMatchPulse {
  0% {
    transform: scale(0.98);
    background: rgba(66, 133, 244, 0.15);
  }
  50% {
    transform: scale(1.01);
  }
  100% {
    transform: scale(1);
    background: rgba(66, 133, 244, 0.08);
  }
}

@keyframes activeMatchBar {
  0% {
    opacity: 0;
    height: 20%;
    box-shadow: 0 0 0 var(--accent-primary);
  }
  50% {
    height: 90%;
    box-shadow: 0 0 12px var(--accent-primary);
  }
  100% {
    opacity: 1;
    height: 80%;
    box-shadow: 0 0 8px var(--accent-primary);
  }
}

.dark .message-item.is-active-match {
  background: rgba(66, 133, 244, 0.15);
}
</style>
