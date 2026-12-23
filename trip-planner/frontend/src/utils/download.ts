// 移动端友好的文件保存/分享工具。
// 手机浏览器大多不支持 <a download>，点击会跳转到 blob: 地址卡住（无法保存）。
// 策略：手机优先 Web Share（系统分享面板可存到文件/相册）→ 图片长按保存浮层 → 新窗口打开兜底；桌面保持 a.download。

export type SaveOutcome = 'shared' | 'downloaded' | 'opened'

interface FileItem {
  blob: Blob
  filename: string
}

export function isMobileLike(): boolean {
  if (typeof window === 'undefined') return false
  const ua = navigator.userAgent || ''
  const uaMobile = /Android|iPhone|iPad|iPod|Mobile|HarmonyOS/i.test(ua)
  const coarse =
    typeof window.matchMedia === 'function' && window.matchMedia('(pointer: coarse)').matches
  return uaMobile || coarse
}

function toFile(item: FileItem): File {
  return new File([item.blob], item.filename, {
    type: item.blob.type || 'application/octet-stream'
  })
}

async function tryWebShare(files: File[], title: string): Promise<SaveOutcome | null> {
  const nav = navigator as any
  if (!nav?.share || !nav?.canShare) return null
  try {
    if (!nav.canShare({ files })) return null
    await nav.share({ files, title })
    return 'shared'
  } catch (e: any) {
    // 用户主动取消分享面板：视为已完成，不再弹下载
    if (e?.name === 'AbortError') return 'shared'
    return null
  }
}

function desktopDownload(item: FileItem) {
  const url = URL.createObjectURL(item.blob)
  const a = document.createElement('a')
  a.href = url
  a.download = item.filename
  a.rel = 'noopener'
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 5000)
}

function openInNewTab(item: FileItem) {
  const url = URL.createObjectURL(item.blob)
  const w = window.open(url, '_blank')
  if (!w) {
    // 弹窗被拦截时退回当前页跳转
    location.href = url
    return
  }
  // 留足时间给慢速浏览器加载后再释放
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

let overlayStyleInjected = false

/** 图片兜底：全屏展示图片，提示长按保存到相册（几乎所有手机浏览器都支持长按图片保存） */
function openImageSaver(item: FileItem) {
  if (!overlayStyleInjected) {
    const style = document.createElement('style')
    style.textContent = `
.trip-img-save-mask{position:fixed;inset:0;z-index:10000;background:rgba(0,0,0,.72);display:flex;align-items:center;justify-content:center;padding:20px}
.trip-img-save-box{max-width:min(92vw,520px);max-height:86vh;background:#fff;border-radius:16px;padding:14px;display:flex;flex-direction:column;gap:10px;overflow:hidden}
.trip-img-save-title{text-align:center;font-size:14px;color:#333;font-weight:600}
.trip-img-save-box img{max-width:100%;max-height:62vh;object-fit:contain;border-radius:10px;background:#f5f5f5;-webkit-touch-callout:default;user-select:auto}
.trip-img-save-close{appearance:none;border:0;background:#9edfb4;color:#1f5f3f;font-size:15px;font-weight:600;border-radius:999px;padding:11px 0;width:100%;cursor:pointer}
`
    document.head.appendChild(style)
    overlayStyleInjected = true
  }
  const url = URL.createObjectURL(item.blob)
  const mask = document.createElement('div')
  mask.className = 'trip-img-save-mask'
  mask.innerHTML = `
<div class="trip-img-save-box">
  <div class="trip-img-save-title">长按下方图片可保存到相册</div>
  <img src="${url}" alt="${item.filename.replace(/"/g, '')}" />
  <button type="button" class="trip-img-save-close">关 闭</button>
</div>`
  document.body.appendChild(mask)
  const close = () => {
    mask.remove()
    URL.revokeObjectURL(url)
  }
  mask.addEventListener('click', (e) => {
    if (e.target === mask) close()
  })
  mask.querySelector('button')!.addEventListener('click', close)
}

/**
 * 保存/分享多个文件。
 * 手机：一次 Web Share 面板带走全部文件；不支持分享时图片走长按保存浮层、其他类型新窗口打开。
 * 桌面：逐个 a.download 直接下载。
 */
export async function saveFiles(items: FileItem[], title = '行程文件'): Promise<SaveOutcome> {
  const list = items.filter((i) => i && i.blob)
  if (!list.length) return 'downloaded'

  if (isMobileLike()) {
    const shared = await tryWebShare(list.map(toFile), title)
    if (shared) return shared

    // 不支持 Web Share：图片用长按保存浮层；多文件时优先展示图片，其余打开预览
    const image = list.find((i) => (i.blob.type || '').startsWith('image/'))
    if (image) {
      openImageSaver(image)
      const rest = list.filter((i) => i !== image)
      if (rest.length) openInNewTab(rest[0])
    } else {
      openInNewTab(list[0])
    }
    return 'opened'
  }

  list.forEach(desktopDownload)
  return 'downloaded'
}

/** 保存单个文件 */
export async function saveFile(blob: Blob, filename: string, title?: string): Promise<SaveOutcome> {
  return saveFiles([{ blob, filename }], title || filename)
}
