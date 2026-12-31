/**
 * 轻量浏览器端 16kHz 单声道 WAV 录音器（零依赖，兼容 Chrome / Edge / Safari / iOS / Android）
 * 统一输出标准 PCM WAV，避免各浏览器 MediaRecorder(webm/mp4/ogg) 与云端 ASR 编解码不兼容问题。
 */
export interface WavRecorderSession {
  stop: () => Promise<Blob>
  cancel: () => void
}

function downsampleTo16k(samples: Float32Array, inputSampleRate: number): Int16Array {
  const targetRate = 16000
  const ratio = inputSampleRate / targetRate
  const newLength = Math.max(1, Math.round(samples.length / ratio))
  const result = new Int16Array(newLength)
  let offsetResult = 0
  let offsetBuffer = 0
  while (offsetResult < newLength) {
    const nextOffsetBuffer = Math.min(samples.length, Math.round((offsetResult + 1) * ratio))
    let accum = 0
    let count = 0
    for (let i = offsetBuffer; i < nextOffsetBuffer; i++) {
      accum += samples[i]
      count++
    }
    const avg = count > 0 ? accum / count : 0
    const clamped = Math.max(-1, Math.min(1, avg))
    result[offsetResult] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff
    offsetResult++
    offsetBuffer = nextOffsetBuffer
  }
  return result
}

function encodeWav(pcm16: Int16Array, sampleRate = 16000): Blob {
  const buffer = new ArrayBuffer(44 + pcm16.length * 2)
  const view = new DataView(buffer)
  const writeStr = (offset: number, s: string) => {
    for (let i = 0; i < s.length; i++) view.setUint8(offset + i, s.charCodeAt(i))
  }
  writeStr(0, 'RIFF')
  view.setUint32(4, 36 + pcm16.length * 2, true)
  writeStr(8, 'WAVE')
  writeStr(12, 'fmt ')
  view.setUint32(16, 16, true) // PCM chunk size
  view.setUint16(20, 1, true) // PCM format
  view.setUint16(22, 1, true) // mono
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true) // byte rate
  view.setUint16(32, 2, true) // block align
  view.setUint16(34, 16, true) // bits per sample
  writeStr(36, 'data')
  view.setUint32(40, pcm16.length * 2, true)
  let offset = 44
  for (let i = 0; i < pcm16.length; i++, offset += 2) {
    view.setInt16(offset, pcm16[i], true)
  }
  return new Blob([buffer], { type: 'audio/wav' })
}

export async function startWavRecording(): Promise<WavRecorderSession> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error('NO_GET_USER_MEDIA')
  }
  const AudioCtx = window.AudioContext || (window as any).webkitAudioContext
  if (!AudioCtx) {
    throw new Error('NO_AUDIO_CONTEXT')
  }
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
  })
  const ctx = new AudioCtx()
  if (ctx.state === 'suspended') {
    await ctx.resume()
  }
  const source = ctx.createMediaStreamSource(stream)
  const processor = ctx.createScriptProcessor(4096, 1, 1)
  const chunks: Float32Array[] = []
  let totalLength = 0
  let closed = false

  processor.onaudioprocess = (e) => {
    if (closed) return
    const input = e.inputBuffer.getChannelData(0)
    const copy = new Float32Array(input.length)
    copy.set(input)
    chunks.push(copy)
    totalLength += copy.length
  }

  source.connect(processor)
  processor.connect(ctx.destination)

  const cleanup = () => {
    if (closed) return
    closed = true
    try { processor.disconnect() } catch { /* ignore */ }
    try { source.disconnect() } catch { /* ignore */ }
    stream.getTracks().forEach((t) => t.stop())
    ctx.close().catch(() => { /* ignore */ })
  }

  return {
    stop: async () => {
      const sampleRate = ctx.sampleRate || 48000
      cleanup()
      if (!totalLength) return new Blob([], { type: 'audio/wav' })
      const merged = new Float32Array(totalLength)
      let pos = 0
      for (const c of chunks) {
        merged.set(c, pos)
        pos += c.length
      }
      const pcm16 = downsampleTo16k(merged, sampleRate)
      return encodeWav(pcm16, 16000)
    },
    cancel: () => {
      cleanup()
    },
  }
}
