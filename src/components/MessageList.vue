<template>
  <div class="message-list" ref="messageListRef">
    <div v-if="displayedMessages.length > 0" class="conversation-toolbar">
      <span class="message-count">共 {{ displayedMessages.length }} 条消息</span>
      <button
        type="button"
        class="copy-conversation-button"
        title="复制当前对话的全部消息"
        aria-label="复制当前对话的全部消息"
        @click="copyConversation"
      >
        {{ isConversationCopied ? '已复制' : '复制对话' }}
      </button>
    </div>

    <div
      v-for="message in displayedMessages"
      :key="message.id"
      class="message-item"
      :class="message.role"
    >
      <div class="message-avatar">
        {{ message.role === 'user' ? '我' : 'AI' }}
      </div>
      <div class="message-content">
        <div class="message-text">{{ message.content }}</div>
        <div class="message-meta">
          <span class="message-time">{{ formatTime(message.timestamp) }}</span>
          <button
            type="button"
            class="copy-message-button"
            :class="{ copied: copiedMessageId === message.id }"
            :title="copiedMessageId === message.id ? '消息已复制' : '复制这条消息'"
            :aria-label="copiedMessageId === message.id ? '消息已复制' : '复制这条消息'"
            @click="copyMessage(message)"
          >
            {{ copiedMessageId === message.id ? '已复制' : '复制' }}
          </button>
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

    <Transition name="toast">
      <div
        v-if="toast.visible"
        class="copy-toast"
        :class="toast.type"
        :role="toast.type === 'error' ? 'alert' : 'status'"
        :aria-live="toast.type === 'error' ? 'assertive' : 'polite'"
      >
        {{ toast.message }}
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick, computed, onUnmounted } from 'vue'
import type { Message } from '@/stores/chat'
import { copyTextToClipboard } from '@/utils/clipboard'

const props = defineProps<{
  messages: Message[]
  isGenerating: boolean
}>()

const messageListRef = ref<HTMLElement>()
const copiedMessageId = ref<string | null>(null)
const isConversationCopied = ref(false)
const toast = ref<{ message: string; type: 'success' | 'error'; visible: boolean }>({
  message: '',
  type: 'success',
  visible: false
})
let toastTimer: ReturnType<typeof setTimeout> | undefined
let copiedStateTimer: ReturnType<typeof setTimeout> | undefined

const displayedMessages = computed(() => {
  return props.messages.filter(m => m.content.trim() !== '')
})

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

watch(() => props.messages, () => {
  resetCopyFeedback()
})

function formatTime(timestamp: number): string {
  const date = new Date(timestamp)
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function showToast(message: string, type: 'success' | 'error') {
  if (toastTimer) clearTimeout(toastTimer)
  toast.value = { message, type, visible: true }
  toastTimer = setTimeout(() => {
    toast.value.visible = false
    toastTimer = undefined
  }, 2200)
}

function resetCopyFeedback() {
  if (toastTimer) clearTimeout(toastTimer)
  if (copiedStateTimer) clearTimeout(copiedStateTimer)
  toastTimer = undefined
  copiedStateTimer = undefined
  copiedMessageId.value = null
  isConversationCopied.value = false
  toast.value.visible = false
}

function showCopiedState(messageId?: string) {
  if (copiedStateTimer) clearTimeout(copiedStateTimer)
  copiedMessageId.value = messageId ?? null
  isConversationCopied.value = !messageId
  copiedStateTimer = setTimeout(() => {
    copiedMessageId.value = null
    isConversationCopied.value = false
    copiedStateTimer = undefined
  }, 1600)
}

async function copyMessage(message: Message) {
  const sourceMessages = props.messages

  try {
    await copyTextToClipboard(message.content)
    if (props.messages !== sourceMessages) return
    showCopiedState(message.id)
    showToast('消息已复制到剪贴板', 'success')
  } catch (error) {
    if (props.messages !== sourceMessages) return
    console.error('复制消息失败', error)
    showToast('复制失败，请检查浏览器剪贴板权限', 'error')
  }
}

function formatConversation(messages: Message[]): string {
  return messages
    .map(message => {
      const role = message.role === 'user' ? '我' : 'AI'
      return `${role}  ${formatTime(message.timestamp)}\n${message.content}`
    })
    .join('\n\n')
}

async function copyConversation() {
  const sourceMessages = props.messages
  const copiedMessages = displayedMessages.value.slice()
  const text = formatConversation(copiedMessages)
  const copiedCount = copiedMessages.length

  try {
    await copyTextToClipboard(text)
    if (props.messages !== sourceMessages) return
    showCopiedState()
    showToast(`已复制 ${copiedCount} 条消息`, 'success')
  } catch (error) {
    if (props.messages !== sourceMessages) return
    console.error('复制对话失败', error)
    showToast('复制失败，请检查浏览器剪贴板权限', 'error')
  }
}

onUnmounted(() => {
  resetCopyFeedback()
})
</script>

<style scoped>
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  position: relative;
}

.conversation-toolbar {
  position: sticky;
  top: 0;
  z-index: 2;
  min-height: 42px;
  margin: -4px 0 18px;
  padding: 6px 8px 6px 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
  backdrop-filter: blur(8px);
}

.message-count {
  color: #64748b;
  font-size: 12px;
}

.copy-conversation-button,
.copy-message-button {
  border: 1px solid #cbd5e1;
  background: #fff;
  color: #334155;
  cursor: pointer;
  font: inherit;
  transition: border-color 0.2s, background 0.2s, color 0.2s;
}

.copy-conversation-button {
  min-width: 76px;
  height: 30px;
  padding: 0 12px;
  border-radius: 6px;
  font-size: 12px;
}

.copy-conversation-button:hover,
.copy-message-button:hover {
  border-color: #4a90e2;
  background: #eff6ff;
  color: #2563eb;
}

.copy-conversation-button:focus-visible,
.copy-message-button:focus-visible {
  outline: 2px solid #2563eb;
  outline-offset: 2px;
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
  background: #4a90e2;
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: bold;
  flex-shrink: 0;
}

.message-item.assistant .message-avatar {
  background: #10a37f;
}

.message-content {
  max-width: 70%;
  margin: 0 12px;
}

.message-text {
  padding: 12px 16px;
  border-radius: 12px;
  background: #f0f0f0;
  line-height: 1.6;
  word-wrap: break-word;
  white-space: pre-wrap;
}

.message-item.user .message-text {
  background: #4a90e2;
  color: white;
}

.message-time {
  font-size: 12px;
  color: #999;
}

.message-meta {
  min-height: 30px;
  margin-top: 3px;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.message-item.user .message-meta {
  justify-content: flex-start;
}

.copy-message-button {
  width: 52px;
  height: 26px;
  padding: 0;
  border-radius: 6px;
  font-size: 12px;
  opacity: 1;
}

.copy-message-button.copied {
  color: #047857;
}

.copy-toast {
  position: fixed;
  top: 20px;
  left: 50%;
  z-index: 100;
  min-width: 220px;
  max-width: calc(100vw - 32px);
  padding: 11px 16px;
  transform: translateX(-50%);
  border: 1px solid #bbf7d0;
  border-radius: 8px;
  background: #f0fdf4;
  color: #166534;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.16);
  font-size: 14px;
  text-align: center;
}

.copy-toast.error {
  border-color: #fecaca;
  background: #fef2f2;
  color: #991b1b;
}

.toast-enter-active,
.toast-leave-active {
  transition: opacity 0.2s, transform 0.2s;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translate(-50%, -8px);
}

.typing-indicator {
  display: flex;
  gap: 4px;
  padding: 12px 16px;
  background: #f0f0f0;
  border-radius: 12px;
}

.typing-indicator span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #999;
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
  background: linear-gradient(135deg, #f0f9ff 0%, #fef3c7 100%);
  border-radius: 12px;
  border: 1px solid #e0e7ff;
  min-width: 280px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.thinking-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px dashed #cbd5e1;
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
  color: #334155;
  letter-spacing: 0.5px;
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
  background: linear-gradient(135deg, #60a5fa 0%, #3b82f6 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.step-number {
  font-size: 11px;
  font-weight: 600;
  color: white;
}

.step-text {
  font-size: 13px;
  color: #475569;
  line-height: 1.5;
  flex: 1;
}

.waiting-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
  padding-top: 8px;
  border-top: 1px dashed #cbd5e1;
}

.waiting-text {
  font-size: 13px;
  color: #64748b;
}

.waiting-dots {
  display: inline-flex;
  gap: 2px;
}

.waiting-dots span {
  font-size: 18px;
  font-weight: bold;
  color: #3b82f6;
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
  color: #94a3b8;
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

@media (max-width: 640px) {
  .message-list {
    padding: 12px;
  }

  .conversation-toolbar {
    margin-bottom: 14px;
  }

  .message-avatar {
    width: 34px;
    height: 34px;
    font-size: 12px;
  }

  .message-content {
    max-width: calc(100% - 46px);
    margin: 0 8px;
  }

  .message-text {
    padding: 10px 12px;
  }

  .copy-toast {
    top: auto;
    bottom: 132px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .message-item,
  .thinking-brain,
  .thinking-step,
  .waiting-dots span,
  .typing-indicator span {
    animation: none;
  }

  .copy-conversation-button,
  .copy-message-button,
  .toast-enter-active,
  .toast-leave-active {
    transition: none;
  }
}
</style>
