# 技术文档 - 语音输入与朗读扩展模块
## 1. 整体技术路线
### 核心API
1. Web Speech Recognition：webkitSpeechRecognition，负责语音转文字（语音输入）
2. Web Speech Synthesis：SpeechSynthesis，负责文字转语音（朗读TTS）
### 开发框架
基于Vue3 + TypeScript 开发，原生浏览器API，无需额外引入第三方音频SDK；
### 页面交互
原生input滑块、select下拉框、button按钮完成控制交互，绑定变量联动语音参数。

## 2. 核心代码说明
### 2.1 语音识别核心代码
```typescript
// 初始化语音识别实例
const recognition = new webkitSpeechRecognition()
recognition.continuous = false // 单次识别，说完自动结束
recognition.lang = 'zh-CN' // 设置识别语言中文

// 监听识别结果回调
recognition.onresult = (event) => {
  // 提取识别到的文本
  const text = event.results[0][0].transcript
  inputText.value = text // 回填到输入框
}### 2.2 语音朗读核心代码
```typescript
function speak(text: string) {
  // 创建朗读文本实例
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'zh-CN'
  utterance.rate = speedValue // 绑定页面滑块的语速数值
  // 匹配选择的音色
  const voices = speechSynthesis.getVoices()
  utterance.voice = voices[voiceIndex]

  speechSynthesis.speak(utterance) // 执行朗读
}
### 2.3 控件联动逻辑
1. 语速滑块：双向绑定 `speedValue`，范围0.5~2，实时赋值给utterance.rate；
2. 音色下拉框：切换 `voiceIndex`，从浏览器语音列表选择男声/女声；
3. 浏览器检测：判断 `window.webkitSpeechRecognition` 是否存在，不存在则禁用语音按钮。

## 3. 开发过程遇到的问题与解决方案
### 问题1：页面加载时获取不到浏览器语音列表voices
原因：语音列表加载存在异步延迟，页面初始化直接获取为空
解决：监听 `speechSynthesis.onvoiceschanged` 事件，列表加载完成后再读取音色数组。

### 问题2：部分浏览器麦克风权限被拦截，语音识别无响应
原因：HTTP协议页面无法调用麦克风，仅HTTPS/本地localhost允许麦克风权限
解决：项目本地使用localhost运行；部署时使用HTTPS域名；增加权限提示文案。

### 问题3：连续多次点击朗读，语音重叠混乱
原因：SpeechSynthesis会排队朗读，多次触发会依次播报
解决：每次执行speak前调用 `speechSynthesis.cancel()` 清空队列，停止上一段朗读。

### 问题4：语音识别识别中途不会自动停止，持续录音
解决：设置 `recognition.continuous = false`，单次说话结束自动终止识别。

## 4. 拓展优化方向
1. 增加朗读暂停、停止按钮；
2. 支持多语种识别与朗读切换；
3. 增加音量调节控件；
4. 识别过程实时展示录音状态动画。