# Markdown 渲染增强

## 功能介绍

为 AI 对话助手增加 AI 回复消息的 Markdown 渲染能力，使 AI 生成的回答能够以丰富的富文本形式展示，而非纯文本。

### 已支持的功能

| 功能 | 说明 |
|------|------|
| **代码语法高亮** | 基于 highlight.js，支持 190+ 种编程语言的自动语法高亮，使用 GitHub 风格主题 |
| **Mermaid 流程图** | 支持在 ````mermaid` 代码块中编写流程图、时序图、甘特图等多种图表 |
| **KaTeX 数学公式** | 支持 LaTeX 数学公式，`$...$` 行内公式和 `$$...$$` 块级公式 |
| **GFM (GitHub Flavored Markdown)** | 支持表格、任务列表、删除线、自动链接、引用块等扩展语法 |
| **XSS 安全防护** | 使用 DOMPurify 对渲染后的 HTML 进行白名单过滤，防止 XSS 攻击 |

### 示例效果

**代码高亮**：
````markdown
```javascript
function fibonacci(n) {
  if (n <= 1) return n
  return fibonacci(n - 1) + fibonacci(n - 2)
}
```
````

**Mermaid 流程图**：
````markdown
```mermaid
graph TD
  A[开始] --> B{判断条件}
  B -->|是| C[执行操作]
  B -->|否| D[结束]
```
````

**数学公式**：
```markdown
行内公式：$E = mc^2$
块级公式：$$\sum_{i=1}^{n} x_i = \frac{n(n+1)}{2}$$
```

**GFM 表格**：
```markdown
| 功能 | 状态 | 说明 |
|------|------|------|
| 代码高亮 | ✅ | highlight.js |
| 流程图 | ✅ | Mermaid |
| 公式 | ✅ | KaTeX |
```

## 实现思路

### 整体架构

```
AI 响应内容（纯文本 Markdown）
    │
    ▼
MarkdownRenderer.vue（Vue 组件）
    │
    ▼
renderMarkdown()（src/utils/markdown.ts）
    │
    ├── 1. 提取数学公式（保护 $...$ 和 $$...$$ 不被 marked 破坏）
    ├── 2. marked.parse() 解析 Markdown → HTML
    ├── 3. DOMPurify.sanitize() XSS 清理
    ├── 4. KaTeX 渲染公式占位符
    └── 5. 处理 GFM 任务列表
    │
    ▼
v-html 输出 HTML
    │
    ▼
renderMermaidBlocks()（DOM 挂载后渲染 Mermaid → SVG）
```

### 核心设计决策

1. **异步分离**：marked 同步解析在渲染函数中完成，Mermaid 异步渲染在 `nextTick` 后执行。因为 Mermaid 需要操作真实 DOM 节点，无法通过 `v-html` 一步完成。

2. **公式保护策略**：先用正则提取 `$...$` 和 `$$...$$` 替换为唯一占位符 → marked 解析不会破坏公式 → 最后用 KaTeX 替换回占位符。这避免了 marked 误解析公式中的特殊字符。

3. **安全优先**：DOMPurify 采用白名单策略，只允许安全的 HTML 标签和属性通过，阻止 `<script>`、`onerror` 等危险内容。

4. **渐进增强**：用户消息保持纯文本渲染（`{{ }}`），只有 AI 消息使用 Markdown 渲染，带 `markdown-body` 类名以应用 GFM 样式。

## 使用说明

### 环境要求

- Node.js 16+
- 项目已安装依赖：`npm install`

### 启动项目

```bash
npm run dev
```

### 验证 Markdown 渲染

向 AI 发送以下测试消息来验证各项功能：

**测试代码高亮**：
```
请用 JavaScript 写一个快速排序算法
```

**测试 Mermaid 流程图**：
```
请用 mermaid 画一个用户登录流程图
```

**测试数学公式**：
```
请解释质能方程 E=mc^2 的含义
```

**测试 GFM 表格**：
```
请用表格对比 Vue 3 和 React 18 的主要区别
```

### 文件结构

```
src/
├── utils/
│   └── markdown.ts              # Markdown 渲染核心工具
├── components/
│   ├── MarkdownRenderer.vue     # Markdown 渲染组件
│   └── MessageList.vue          # 消息列表（已集成 MarkdownRenderer）
├── styles/
│   └── markdown.css             # Markdown/GFM 样式
└── main.ts                      # 入口（引入 highlight.js + KaTeX 主题）
```
