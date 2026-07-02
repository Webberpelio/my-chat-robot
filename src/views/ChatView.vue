<template>
  <div class="chat-container">
    <!-- 左侧会话列表 -->
    <div class="sidebar">
      <div class="sidebar-header">
        <button class="new-chat-btn" @click="createNewConversation">
          + 新建对话
        </button>
      </div>
      <ConversationList
        :conversations="chatStore.conversations"
        :current-id="chatStore.currentConversationId"
        @select="handleSelectConversation"
        @delete="handleDeleteConversation"
      />
    </div>

    <!-- 右侧对话区域 -->
    <div class="chat-main">
      <div class="chat-header">
        <div class="header-left">
          <span v-if="chatStore.currentConversation" class="current-title">
            {{ chatStore.currentConversation.title }}
          </span>
        </div>
        <div class="header-right">
          <button
            v-if="chatStore.currentConversation && chatStore.currentConversation.messages.length > 0"
            class="copy-all-btn"
            :class="{ 'copy-success': copyAllSuccess }"
            @click="copyEntireConversation"
            :title="copyAllSuccess ? '已复制整个对话!' : '复制整个对话'"
          >
            <svg v-if="copyAllSuccess" width="14" height="14" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">
              <path d="M20 6L9 17l-5-5" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <svg v-else width="14" height="14" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">
              <path d="M14 2H6C4.9 2 4 2.9 4 4V20C4 21.1 4.9 22 6 22H18C19.1 22 20 21.1 20 20V8L14 2Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M14 2V8H20" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M8 13H16" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M8 17H13" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <span>{{ copyAllSuccess ? '已复制' : '复制对话' }}</span>
          </button>
          <button
            class="theme-toggle-btn"
            @click="chatStore.toggleDarkMode"
            :title="chatStore.darkMode ? '切换到浅色模式' : '切换到深色模式'"
          >
            {{ chatStore.darkMode ? '☀️' : '🌙' }}
          </button>
        </div>
      </div>

      <div v-if="!chatStore.currentConversation" class="empty-state">
        <div class="empty-content">
          <h2>欢迎使用 AI 对话助手</h2>
          <p>点击左侧"新建对话"开始聊天</p>
        </div>
      </div>

      <template v-else>
        <!-- 搜索栏 -->
        <div class="search-bar">
          <div class="search-input-wrapper">
            <span class="search-icon">🔍</span>
            <input
              v-model="chatStore.searchKeyword"
              type="text"
              class="search-input"
              :placeholder="chatStore.useRegex ? '输入正则表达式搜索...' : '搜索消息内容...'"
              @keydown.enter.prevent="handleSearchEnter"
            />
            <button
              v-if="chatStore.searchKeyword"
              class="clear-btn"
              @click="chatStore.clearSearch"
              title="清空搜索"
            >
              ×
            </button>
          </div>
          <div class="search-controls">
            <button
              class="regex-btn"
              :class="{ active: chatStore.useRegex }"
              @click="chatStore.toggleRegex"
              title="切换正则表达式搜索"
            >
              .*
            </button>
            <span v-if="chatStore.searchKeyword" class="result-count">
              {{ chatStore.currentMatchIndex >= 0 ? chatStore.currentMatchIndex + 1 : '?' }}/{{ chatStore.searchResultCount }} 条匹配
            </span>
          </div>
        </div>

        <!-- 消息列表 -->
        <MessageList
          :messages="chatStore.currentConversation.messages"
          :is-generating="chatStore.isGenerating"
          :search-keyword="chatStore.searchKeyword"
          :use-regex="chatStore.useRegex"
          :search-results="chatStore.searchResults"
          :current-match-index="chatStore.currentMatchIndex"
          ref="messageListRef"
        />

        <!-- 思考模式开关 -->
        <div class="thinking-toggle">
          <label class="toggle-switch">
            <input
              type="checkbox"
              :checked="chatStore.thinkingModeEnabled"
              @change="chatStore.toggleThinkingMode"
              :disabled="chatStore.isGenerating"
            />
            <span class="toggle-slider"></span>
          </label>
          <span class="toggle-label">🧠 思考模式</span>
        </div>

        <!-- 输入区域 -->
        <MessageInput
          ref="messageInputRef"
          :disabled="chatStore.isGenerating"
          :is-generating="chatStore.isGenerating"
          @send="handleSendMessage"
          @stop="handleStopGenerating"
        />
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useChatStore } from '@/stores/chat'
import MessageList from '@/components/MessageList.vue'
import MessageInput from '@/components/MessageInput.vue'
import ConversationList from '@/components/ConversationList.vue'

const chatStore = useChatStore()
const messageInputRef = ref<InstanceType<typeof MessageInput>>()
const messageListRef = ref<InstanceType<typeof MessageList>>()
const copyAllSuccess = ref<boolean>(false)

// 创建新会话
function createNewConversation() {
  chatStore.createConversation()
  messageInputRef.value?.focus()
}

// 选择会话
function handleSelectConversation(id: string) {
  chatStore.switchConversation(id)
  messageInputRef.value?.focus()
}

// 删除会话
function handleDeleteConversation(id: string) {
  if (confirm('确定要删除这个对话吗？')) {
    chatStore.deleteConversation(id)
  }
}

// 搜索框回车：跳到下一个匹配项
function handleSearchEnter() {
  if (chatStore.searchResultCount === 0) return
  chatStore.gotoNextMatch()
  messageListRef.value?.scrollToMatch(chatStore.currentMatchIndex)
}

// 发送消息
async function handleSendMessage(content: string) {
  try {
    await chatStore.sendMessage(content)
    messageInputRef.value?.focus()
  } catch (error) {
    alert('发送消息失败，请检查网络连接和 API 配置')
  }
}

// 停止生成
function handleStopGenerating() {
  chatStore.stopGenerating()
  messageInputRef.value?.focus()
}

// 复制整个对话
async function copyEntireConversation() {
  if (!chatStore.currentConversation) return
  const messages = chatStore.currentConversation.messages.filter(m => m.content.trim())
  if (messages.length === 0) return

  const formatted = messages.map(m => {
    const time = new Date(m.timestamp).toLocaleString('zh-CN')
    const role = m.role === 'user' ? '我' : 'AI'
    return `[${time}] ${role}：\n${m.content}`
  }).join('\n\n---\n\n')

  const header = `对话：${chatStore.currentConversation.title}\n时间：${new Date(chatStore.currentConversation.createdAt).toLocaleString('zh-CN')}\n共 ${messages.length} 条消息\n\n`
  const fullText = header + formatted

  try {
    await navigator.clipboard.writeText(fullText)
  } catch (err) {
    // Fallback
    const textarea = document.createElement('textarea')
    textarea.value = fullText
    textarea.style.position = 'fixed'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    document.body.removeChild(textarea)
  }

  copyAllSuccess.value = true
  setTimeout(() => {
    copyAllSuccess.value = false
  }, 2000)
}
</script>

<style scoped>
.chat-container {
  display: flex;
  height: 100vh;
  width: 100%;
  background: var(--bg-primary);
  overflow: hidden;
  transition: background-color 0.3s ease;
}

.sidebar {
  width: 260px;
  background: var(--bg-secondary);
  border-right: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  transition: background-color 0.3s ease, border-color 0.3s ease;
}

.sidebar-header {
  padding: 16px;
  border-bottom: 1px solid var(--border-color);
  transition: border-color 0.3s ease;
}

.new-chat-btn {
  width: 100%;
  padding: 12px;
  background: var(--accent-primary);
  color: var(--text-inverse);
  border: none;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
  transition: background 0.3s;
}

.new-chat-btn:hover {
  background: var(--accent-hover);
}

.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: var(--bg-secondary);
  min-width: 0;
  transition: background-color 0.3s ease;
}

.chat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 20px;
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
  transition: border-color 0.3s ease;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.current-title {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
  transition: color 0.3s ease;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.theme-toggle-btn {
  width: 36px;
  height: 36px;
  border: 1px solid var(--border-color);
  background: var(--bg-tertiary);
  border-radius: 8px;
  font-size: 16px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.3s;
}

.theme-toggle-btn:hover {
  background: var(--bg-hover);
  transform: rotate(15deg);
}

.copy-all-btn {
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--border-color);
  background: var(--bg-tertiary);
  border-radius: 8px;
  font-size: 13px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: var(--text-primary);
  transition: all 0.2s ease;
  white-space: nowrap;
}

.copy-all-btn:hover {
  background: var(--bg-hover);
  border-color: var(--accent-primary);
  color: var(--accent-primary);
}

.copy-all-btn.copy-success {
  background: rgba(76, 175, 80, 0.12);
  border-color: rgba(76, 175, 80, 0.5);
  color: #4caf50;
  animation: copyAllSuccess 0.4s ease;
}

@keyframes copyAllSuccess {
  0% {
    transform: scale(1);
  }
  50% {
    transform: scale(1.08);
  }
  100% {
    transform: scale(1);
  }
}

.empty-state {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.empty-content {
  text-align: center;
  color: var(--text-muted);
  transition: color 0.3s ease;
}

.empty-content h2 {
  font-size: 24px;
  margin-bottom: 12px;
  color: var(--text-primary);
}

.empty-content p {
  font-size: 14px;
}

.thinking-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 20px;
  background: var(--bg-tertiary);
  border-top: 1px solid var(--border-color);
  transition: background-color 0.3s ease, border-color 0.3s ease;
}

.toggle-switch {
  position: relative;
  display: inline-block;
  width: 44px;
  height: 24px;
  cursor: pointer;
}

.toggle-switch input {
  opacity: 0;
  width: 0;
  height: 0;
}

.toggle-slider {
  position: absolute;
  cursor: pointer;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: var(--toggle-bg);
  transition: 0.3s;
  border-radius: 24px;
}

.toggle-slider:before {
  position: absolute;
  content: "";
  height: 18px;
  width: 18px;
  left: 3px;
  bottom: 3px;
  background-color: var(--text-inverse);
  transition: 0.3s;
  border-radius: 50%;
}

.toggle-switch input:checked + .toggle-slider {
  background: var(--accent-gradient);
}

.toggle-switch input:checked + .toggle-slider:before {
  transform: translateX(20px);
}

.toggle-switch input:disabled + .toggle-slider {
  opacity: 0.5;
  cursor: not-allowed;
}

.toggle-label {
  font-size: 13px;
  color: var(--text-secondary);
  user-select: none;
}

.search-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 20px;
  background: var(--bg-tertiary);
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
  transition: background-color 0.3s ease, border-color 0.3s ease;
}

.search-input-wrapper {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  transition: all 0.3s ease;
}

.search-input-wrapper:focus-within {
  border-color: var(--accent-primary);
  box-shadow: 0 0 0 2px rgba(74, 144, 226, 0.1);
}

.search-icon {
  font-size: 14px;
  opacity: 0.7;
}

.search-input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font-size: 14px;
  color: var(--text-primary);
  font-family: inherit;
}

.search-input::placeholder {
  color: var(--text-muted);
}

.clear-btn {
  width: 24px;
  height: 24px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  font-size: 18px;
  cursor: pointer;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
}

.clear-btn:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.search-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.regex-btn {
  padding: 6px 12px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  border-radius: 6px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s ease;
  font-family: monospace;
}

.regex-btn:hover {
  background: var(--bg-hover);
}

.regex-btn.active {
  background: var(--accent-primary);
  color: var(--text-inverse);
  border-color: var(--accent-primary);
}

.result-count {
  font-size: 13px;
  color: var(--text-secondary);
  padding: 6px 12px;
  background: var(--bg-secondary);
  border-radius: 6px;
  white-space: nowrap;
}
</style>
