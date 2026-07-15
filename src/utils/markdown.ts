/**
 * Markdown 渲染工具
 * 集成 marked + highlight.js + DOMPurify + Mermaid + KaTeX
 */
import { marked } from 'marked'
import hljs from 'highlight.js'
import DOMPurify from 'dompurify'
import katex from 'katex'
import mermaid from 'mermaid'

// 初始化 Mermaid
mermaid.initialize({
  startOnLoad: false,
  theme: 'default',
  securityLevel: 'loose',
  fontFamily: 'inherit',
})

// 配置 marked 的代码高亮
const renderer = new marked.Renderer()
renderer.code = function ({ text, lang }: { text: string; lang?: string }): string {
  if (lang === 'mermaid') {
    return `<pre class="mermaid-placeholder"><code class="language-mermaid">${escapeHtml(text)}</code></pre>`
  }
  if (lang && hljs.getLanguage(lang)) {
    try {
      const highlighted = hljs.highlight(text, { language: lang }).value
      return `<pre><code class="hljs language-${lang}">${highlighted}</code></pre>`
    } catch {
      // 回退
    }
  }
  const autoHighlighted = hljs.highlightAuto(text).value
  return `<pre><code class="hljs">${autoHighlighted}</code></pre>`
}

marked.setOptions({
  breaks: true,        // GFM 换行
  gfm: true,           // GitHub Flavored Markdown
  renderer,            // 应用自定义 renderer
})

/**
 * 转义 HTML 特殊字符
 */
function escapeHtml(text: string): string {
  const map: Record<string, string> = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#039;',
  }
  return text.replace(/[&<>"']/g, (c) => map[c] || c)
}

/**
 * 预处理：保护数学公式块，防止被 marked 破坏
 * 返回替换后的文本和映射表
 */
interface FormulaBlock {
  type: 'inline' | 'block'
  content: string
}

function extractFormulas(text: string): { cleaned: string; formulas: Map<string, FormulaBlock> } {
  const formulas = new Map<string, FormulaBlock>()
  let counter = 0

  // 先处理 $$...$$ 块级公式（用占位符替换）
  let cleaned = text.replace(/\$\$([\s\S]*?)\$\$/g, (_match: string, formula: string) => {
    const id = `__FBLOCK_${counter++}__`
    formulas.set(id, { type: 'block', content: formula.trim() })
    return `\n${id}\n`
  })

  // 再处理 $...$ 行内公式
  cleaned = cleaned.replace(/\$(.*?)\$/g, (_match: string, formula: string) => {
    const id = `__FINLINE_${counter++}__`
    formulas.set(id, { type: 'inline', content: formula })
    return id
  })

  return { cleaned, formulas }
}

/**
 * 渲染公式占位符为 KaTeX HTML
 */
function renderFormula(_id: string, formula: FormulaBlock): string {
  try {
    if (formula.type === 'block') {
      return katex.renderToString(formula.content, {
        displayMode: true,
        throwOnError: false,
        trust: false,
        strict: false,
      })
    } else {
      return katex.renderToString(formula.content, {
        displayMode: false,
        throwOnError: false,
        trust: false,
        strict: false,
      })
    }
  } catch {
    // KaTeX 渲染失败回退为原始文本
    return formula.type === 'block'
      ? `<pre>$$${escapeHtml(formula.content)}$$</pre>`
      : `<code>$${escapeHtml(formula.content)}$</code>`
  }
}

/**
 * 检查内容中是否包含 Mermaid 代码块
 */
export function hasMermaidBlock(html: string): boolean {
  return /<pre class="mermaid-placeholder">/.test(html)
}

/**
 * 渲染所有 Mermaid 代码块为 SVG
 * 在 DOM 挂载后调用
 */
export async function renderMermaidBlocks(container: HTMLElement): Promise<void> {
  const placeholders = container.querySelectorAll('.mermaid-placeholder')
  if (placeholders.length === 0) return

  const tasks: Promise<void>[] = []

  placeholders.forEach((placeholder) => {
    const codeEl = placeholder.querySelector('code.language-mermaid')
    if (!codeEl) return

    const code = codeEl.textContent || ''
    const id = `mermaid-${Math.random().toString(36).slice(2, 9)}`

    const wrapper = document.createElement('div')
    wrapper.className = 'mermaid-container'
    wrapper.id = id
    wrapper.textContent = code

    placeholder.parentNode?.replaceChild(wrapper, placeholder)

    tasks.push(
      mermaid.run({ nodes: [wrapper] }).catch(() => {
        // 如果渲染失败，显示原始代码
        wrapper.innerHTML = `<pre class="mermaid-error"><code>${escapeHtml(code)}</code></pre>`
      })
    )
  })

  await Promise.all(tasks)
}

/**
 * 渲染 Markdown 为安全的 HTML
 */
export function renderMarkdown(content: string): string {
  if (!content) return ''

  // 1. 提取数学公式保护起来
  const { cleaned, formulas } = extractFormulas(content)

  // 2. marked 解析 Markdown → HTML
  let html: string
  try {
    html = marked.parse(cleaned) as string
  } catch {
    html = escapeHtml(content)
  }

  // 3. DOMPurify 清理 XSS（允许必要的标签和属性）
  html = DOMPurify.sanitize(html, {
    ALLOWED_TAGS: [
      'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
      'p', 'br', 'hr',
      'ul', 'ol', 'li',
      'blockquote', 'pre', 'code',
      'table', 'thead', 'tbody', 'tr', 'th', 'td',
      'strong', 'em', 'del', 's', 'ins',
      'a', 'img',
      'span', 'div',
      'input',
    ],
    ALLOWED_ATTR: ['href', 'src', 'alt', 'title', 'class', 'id', 'target', 'rel', 'type', 'checked', 'disabled'],
    ALLOW_DATA_ATTR: false,
  })

  // 4. 还原公式为 KaTeX HTML
  formulas.forEach((formula, id) => {
    html = html.replace(
      id,
      renderFormula(id, formula)
    )
  })

  // 5. 处理 GFM 任务列表（checkboxes）
  html = html.replace(
    /<li>\s*\[([ xX])\]\s*(.+?)<\/li>/g,
    (_match: string, checked: string, content: string) => {
      const isChecked = checked.toLowerCase() === 'x'
      return `<li class="task-list-item"><input type="checkbox" disabled ${
        isChecked ? 'checked' : ''
      } />${content}</li>`
    }
  )

  return html
}

export default renderMarkdown
