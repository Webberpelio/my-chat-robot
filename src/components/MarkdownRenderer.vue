<template>
  <div
    class="markdown-renderer"
    ref="rendererRef"
    v-html="renderedHtml"
  ></div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { renderMarkdown, renderMermaidBlocks } from '@/utils/markdown'

const props = defineProps<{
  content: string
}>()

const rendererRef = ref<HTMLElement>()
const renderedHtml = ref('')

/**
 * 渲染内容并处理 Mermaid
 */
async function render() {
  const html = renderMarkdown(props.content)
  renderedHtml.value = html

  // 等待 v-html 更新 DOM 后渲染 Mermaid
  await nextTick()
  if (rendererRef.value) {
    await renderMermaidBlocks(rendererRef.value)
  }
}

// 监听内容变化（包括流式追加）
watch(() => props.content, () => {
  render()
}, { immediate: true })
</script>

<style scoped>
.markdown-renderer {
  word-wrap: break-word;
  line-height: 1.7;
}
</style>
