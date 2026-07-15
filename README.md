# AI 对话助手：消息复制与分享

第 3 组课程作业，在原有 Vue 3 AI 对话助手中实现单条消息复制和整段对话复制功能。

## 功能介绍

### 单条消息复制

- 每条用户消息和 AI 消息下方都有“复制”按钮。
- 点击后仅复制当前消息正文，不包含页面样式或其他消息。
- 复制成功后，按钮会短暂显示“已复制”，页面顶部同时显示成功提示。

### 整段对话复制

- 消息列表顶部提供“复制对话”按钮。
- 点击后复制当前会话中所有非空消息。
- 复制结果按角色、时间和正文排版，例如：

```text
我  14:30
请介绍一下 Vue 3。

AI  14:31
Vue 3 是一个用于构建用户界面的渐进式框架。
```

### 操作反馈与兼容处理

- 成功时显示“消息已复制到剪贴板”或已复制的消息数量。
- 失败时显示“复制失败，请检查浏览器剪贴板权限”。
- 优先使用 Clipboard API；浏览器不支持或拒绝访问时，自动尝试兼容复制方案。
- 支持鼠标、键盘和移动端触控操作。

## 实现思路

1. 在 `src/utils/clipboard.ts` 中封装统一复制函数，集中处理空内容、Clipboard API 和兼容回退。
2. 在 `MessageList.vue` 中为每条消息渲染复制按钮，并通过消息对象获取对应正文。
3. 使用计算属性过滤空消息，将当前会话格式化为纯文本后一次性写入剪贴板。
4. 使用 Vue 响应式状态控制按钮反馈和 Toast，定时自动恢复，不改变消息列表布局。
5. 增加键盘焦点、移动端常显按钮和减少动画模式，保证不同设备上的可用性。

## 使用说明

### 环境要求

- Node.js 18 或更高版本
- npm 9 或更高版本
- 支持现代 JavaScript 的浏览器

### 安装与启动

```bash
npm install
Copy-Item .env.example .env
npm run dev
```

浏览器打开终端显示的本地地址。配置大模型服务时，编辑 `.env`：

```dotenv
VITE_API_BASE_URL=https://api.openai.com/v1
VITE_API_KEY=sk-your-api-key-here
VITE_API_MODEL=gpt-3.5-turbo
VITE_API_MAX_TOKENS=2000
VITE_API_TEMPERATURE=0.7
```

不要提交包含真实密钥的 `.env` 文件。

### 操作流程

1. 点击左侧“新建对话”，发送消息并等待 AI 回复。
2. 点击任意消息下方的“复制”，粘贴后可看到该条消息正文。
3. 点击消息列表顶部的“复制对话”，粘贴后可看到按顺序排列的完整对话。
4. 观察页面顶部提示，确认复制成功；浏览器禁止剪贴板访问时会显示失败原因。

### 构建检查

```bash
npm run build
```

## 验收清单

- [x] 每条消息有复制按钮
- [x] 点击后可复制单条消息内容
- [x] 支持复制当前整段对话
- [x] 复制成功或失败有 Toast 提示
- [x] 支持不具备 Clipboard API 的浏览器回退方案
- [x] 适配桌面端、移动端和键盘操作

## 主要文件

```text
src/
├── components/
│   └── MessageList.vue    # 消息按钮、整段复制、Toast 与交互样式
├── stores/
│   └── chat.ts            # 会话和消息数据结构
└── utils/
    └── clipboard.ts       # 剪贴板写入与兼容回退
TECH.md                    # 技术路线与核心实现说明
```

## 分支与提交建议

```bash
git checkout -b feature/group-3-message-copy
git add README.md TECH.md src/components/MessageList.vue src/views/ChatView.vue src/utils/clipboard.ts
git commit -m "feat: 实现消息复制与对话分享功能"
git push origin feature/group-3-message-copy
```
