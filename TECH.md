# Markdown 渲染增强 — 技术文档

## 技术路线

### 技术选型

| 需求 | 选用方案 | 备选方案 | 选型理由 |
|------|----------|----------|----------|
| Markdown 解析 | **marked.js** v18 | markdown-it | 题目明确要求使用 marked，API 简洁，GFM 原生支持 |
| 代码高亮 | **highlight.js** | Prism.js | 题目示例使用 hljs，190+ 语言自动检测，无需手动选择语言包 |
| XSS 防护 | **DOMPurify** | sanitize-html | 浏览器端安全性最佳，白名单过滤，题目明确提及 |
| 流程图 | **Mermaid** | — | 类 Markdown 语法，支持 20+ 图表类型，纯前端渲染为 SVG |
| 数学公式 | **KaTeX** | MathJax | 渲染速度远快于 MathJax，包体积更小，适合实时渲染场景 |

### 渲染管线

```
用户输入 → DeepSeek API → 流式返回 Markdown 文本
                                    │
                                    ▼
                    Pinia Store (chat.ts) 逐 chunk 追加
                                    │
                                    ▼
                    MarkdownRenderer.vue watch 监听
                                    │
                                    ▼
                    ① extractFormulas()     提取 LaTeX 公式占位
                    ② marked.parse()         Markdown → HTML
                    ③ DOMPurify.sanitize()   XSS 白名单过滤
                    ④ renderFormula()        KaTeX 渲染公式
                    ⑤ GFM 任务列表处理          checkbox input 生成
                                    │
                                    ▼
                         v-html 绑定输出 HTML
                                    │
                                    ▼
                    ⑥ renderMermaidBlocks()  替换占位 DOM → Mermaid SVG
```

## 核心代码说明

### 1. Markdown 渲染工具 (`src/utils/markdown.ts`)

#### 1.1 自定义 marked Renderer 实现代码高亮

```typescript
// 创建自定义 Renderer 实例，覆写 code 方法
const renderer = new marked.Renderer()
renderer.code = function ({ text, lang }: { text: string; lang?: string }): string {
  // Mermaid 代码块特殊处理：不进行高亮，生成占位 DOM
  if (lang === 'mermaid') {
    return `<pre class="mermaid-placeholder"><code class="language-mermaid">${escapeHtml(text)}</code></pre>`
  }
  // 指定语言：精确高亮
  if (lang && hljs.getLanguage(lang)) {
    try {
      const highlighted = hljs.highlight(text, { language: lang }).value
      return `<pre><code class="hljs language-${lang}">${highlighted}</code></pre>`
    } catch { /* 回退到自动检测 */ }
  }
  // 未指定语言或高亮失败：自动检测
  const autoHighlighted = hljs.highlightAuto(text).value
  return `<pre><code class="hljs">${autoHighlighted}</code></pre>`
}
```

marked v18 去掉了旧版 `highlight` 配置项，改为通过自定义 `Renderer.code()` 方法实现代码高亮。

#### 1.2 数学公式保护机制

```typescript
function extractFormulas(text: string): { cleaned: string; formulas: Map<string, FormulaBlock> } {
  const formulas = new Map<string, FormulaBlock>()
  let counter = 0

  // 先处理 $$...$$ 块级公式（防止内部 $ 被误匹配）
  let cleaned = text.replace(/\$\$([\s\S]*?)\$\$/g, (_match, formula) => {
    const id = `__FBLOCK_${counter++}__`
    formulas.set(id, { type: 'block', content: formula.trim() })
    return `\n${id}\n`
  })

  // 再处理 $...$ 行内公式
  cleaned = cleaned.replace(/\$(.*?)\$/g, (_match, formula) => {
    const id = `__FINLINE_${counter++}__`
    formulas.set(id, { type: 'inline', content: formula })
    return id
  })

  return { cleaned, formulas }
}
```

**关键设计**：先匹配 `$$...$$` 再匹配 `$...$`，避免块级公式被行内正则错误匹配。

#### 1.3 XSS 安全防护

```typescript
html = DOMPurify.sanitize(html, {
  ALLOWED_TAGS: [
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'p', 'br', 'hr',
    'ul', 'ol', 'li',
    'blockquote', 'pre', 'code',
    'table', 'thead', 'tbody', 'tr', 'th', 'td',
    'strong', 'em', 'del', 's', 'ins',
    'a', 'img',
    'span', 'div',     // KaTeX 和 Mermaid 需要
    'input',           // GFM 任务列表需要
  ],
  ALLOWED_ATTR: ['href', 'src', 'alt', 'title', 'class', 'id', 'target', 'rel', 'type', 'checked', 'disabled'],
  ALLOW_DATA_ATTR: false,  // 禁止 data-* 属性
})
```

DOMPurify 在 marked 输出之后、v-html 之前执行，拦截 `<script>`、`<iframe>`、`onerror` 等危险内容。白名单模式只放行渲染必需的标签。

#### 1.4 Mermaid 异步渲染

```typescript
export async function renderMermaidBlocks(container: HTMLElement): Promise<void> {
  const placeholders = container.querySelectorAll('.mermaid-placeholder')
  // 无 Mermaid 块则直接返回
  if (placeholders.length === 0) return

  // 并行渲染所有 Mermaid 块
  const tasks: Promise<void>[] = []
  placeholders.forEach((placeholder) => {
    // 创建独立 wrapper，调用 mermaid.run() 将其转为 SVG
    const wrapper = document.createElement('div')
    wrapper.className = 'mermaid-container'
    wrapper.textContent = codeContent
    placeholder.parentNode?.replaceChild(wrapper, placeholder)
    tasks.push(mermaid.run({ nodes: [wrapper] }).catch(() => {
      wrapper.innerHTML = `<pre class="mermaid-error"><code>${escapeHtml(codeContent)}</code></pre>`
    }))
  })
  await Promise.all(tasks)
}
```

Mermaid 渲染必须在 DOM 挂载后执行，因为 `mermaid.run()` 需要读取目标节点的 `textContent` 并替换其 `innerHTML` 为 SVG。

### 2. MarkdownRenderer 组件 (`src/components/MarkdownRenderer.vue`)

```typescript
async function render() {
  const html = renderMarkdown(props.content)  // 同步：Markdown → HTML
  renderedHtml.value = html

  await nextTick()                            // 等待 v-html 更新 DOM
  if (rendererRef.value) {
    await renderMermaidBlocks(rendererRef.value)  // 异步：Mermaid → SVG
  }
}

// 流式渲染关键：每次 content 变化都重新渲染
watch(() => props.content, () => { render() }, { immediate: true })
```

**流式渲染处理**：AI 回复是逐 chunk 追加的，每次 `content` 变化触发 `watch` 重新渲染。marked 能正确处理不完整的 Markdown（如未闭合的代码块）。这是最简单的方案，对于对话场景完全够用。

### 3. 消息列表集成 (`src/components/MessageList.vue`)

改动极小，只修改了一个 `<div>`：

```html
<!-- AI 消息：Markdown 渲染 -->
<div v-if="message.role === 'assistant'" class="message-text markdown-body">
  <MarkdownRenderer :content="message.content" />
</div>
<!-- 用户消息：保持纯文本 -->
<div v-else class="message-text">{{ message.content }}</div>
```

并通过 CSS 覆盖 `white-space: pre-wrap` → `white-space: normal`，因为 Markdown 渲染后不需要保留原始换行。

### 4. 样式体系 (`src/styles/markdown.css`)

复刻 GitHub 的 Markdown 渲染样式（github-markdown-css 的设计语言）：

- 标题层次分明（h1/h2 带底部边框）
- 代码块浅灰背景 + 等宽字体栈
- 表格斑马纹 + 表头背景
- 引用块左侧灰色边条
- Mermaid 容器居中 + 溢出滚动
- KaTeX 公式 1.1 倍字号 + 溢出滚动

## 遇到的问题和解决方案

### 问题 1：marked v18 的 `highlight` 选项已废弃

**现象**：TypeScript 编译报错 `'highlight' does not exist in type 'MarkedOptions'`

**原因**：marked v18 移除了旧版 `highlight` 配置项，官方推荐通过自定义 `Renderer.code()` 方法实现。

**解决**：创建 `new marked.Renderer()` 实例，覆写其 `code` 方法，将高亮逻辑内嵌其中，然后通过 `marked.setOptions({ renderer })` 应用。

### 问题 2：marked 会破坏 LaTeX 公式语法

**现象**：`$E=mc^2$` 中的 `^` 被 marked 误解析为 HTML 标签，导致公式显示异常。

**原因**：marked 不认识 LaTeX 语法，会对 `$...$` 内的特殊字符进行 HTML 转义或误解析。

**解决**：在 marked 解析之前先用 `extractFormulas()` 提取所有公式并替换为唯一占位符（`__FBLOCK_0__`、`__FINLINE_0__`），marked 解析后再用 KaTeX 渲染结果替换回占位符。同时注意先匹配 `$$...$$`（块级）再匹配 `$...$`（行内），防止块级公式被行内正则错误截断。

### 问题 3：Mermaid 无法通过 `v-html` 渲染

**现象**：`v-html` 输出 `<pre class="mermaid-placeholder">` 后，Mermaid 图表没有显示。

**原因**：`v-html` 只能输出静态 HTML 字符串，而 Mermaid 需要读取 DOM 节点的 `textContent` 并通过 JavaScript 动态生成 SVG。

**解决**：分离同步和异步渲染步骤。同步阶段（`renderMarkdown`）生成 `<pre class="mermaid-placeholder">` 占位符；异步阶段（`nextTick` 后）通过 `document.querySelectorAll('.mermaid-placeholder')` 查询真实 DOM 节点，创建 Mermaid wrapper 并调用 `mermaid.run()` 替换为 SVG。

### 问题 4：流式渲染时机与 Mermaid 冲突

**现象**：流式输出过程中，不完整的 Mermaid 代码块会导致渲染报错。

**原因**：流式追加时 Mermaid 代码可能还未闭合，`mermaid.run()` 无法解析不完整的图表定义。

**解决**：`renderMermaidBlocks()` 中通过 `.catch()` 捕获渲染异常，失败时回退显示原始代码：

```typescript
mermaid.run({ nodes: [wrapper] }).catch(() => {
  wrapper.innerHTML = `<pre class="mermaid-error"><code>${escapeHtml(code)}</code></pre>`
})
```

这样不完整时不显示错误，等下一轮 watch 触发重试时图表代码已完整，即可成功渲染。

### 问题 5：`white-space: pre-wrap` 与 Markdown 渲染冲突

**现象**：`.message-text` 原本设置了 `white-space: pre-wrap`，导致 Markdown 渲染后出现多余换行和空行。

**原因**：Markdown 渲染后的 HTML 自带 `<p>`、`<br>` 等标签控制排版，不需要 CSS 保留空白符。

**解决**：对 AI 消息的消息气泡追加 `.markdown-body` 类，设置 `white-space: normal`，覆盖父级 `pre-wrap`：

```css
.message-text.markdown-body {
  white-space: normal;
}
```
