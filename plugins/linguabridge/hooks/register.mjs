// Claude Code mod. Uses only public host calls. The original prompt goes to
// a local program over stdin, never to the next prompt handler as context.
const han = /[\u2e80-\u2fff\u3005-\u3007\u3021-\u3029\u3038-\u303b\u3100-\u312f\u31a0-\u31bf\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u{20000}-\u{3ffff}]/u
const failed = "LinguaBridge 无法生成合格的英文译文，本轮未提交。请检查本地模型。"

async function translate($, text, direction) {
  const r = await $.process.run(
    ["python3", "-IB", $.plugin.root + "/translate.py", direction],
    { stdin: text, timeoutMs: 285000 },
  )
  if (r.exitCode !== 0 || r.isStdoutTruncated || !r.stdout.trim()) {
    throw new Error("Local translation failed")
  }
  return r.stdout
}

export function register(on) {
  on("prompt.submit", async ($, e, next) => {
    if (!han.test(e.text)) return next(e)
    if (e.command || e.isMeta || e.text.trimStart().startsWith("/")) {
      return { drop: "此类输入无法安全替换。请在普通消息里提问，或用英文输入命令。" }
    }
    let text
    try {
      text = await translate($, e.text, "en")
      if (han.test(text)) return { drop: failed }
    } catch {
      return { drop: failed }
    }
    return next({ ...e, text })
  }).catch(($, e, next) => next.called ? next(e) : { drop: failed })

  on("turn.complete", async ($, e, next) => {
    const result = await next(e)
    if (e.agentId || e.reason !== "answer" || !e.answer || !/[a-zA-Z]/.test(e.answer)) {
      return result
    }
    try {
      const zh = await translate($, e.answer, "zh")
      if (zh === e.answer) return result
      // Only a note below the answer. Preserve any other mod's existing note.
      const prior = result.text && result.text !== e.answer ? result.text + "\n\n" : ""
      return { ...result, text: prior + "中文译文\n\n" + zh }
    } catch {
      $.ui.log("LinguaBridge 回复翻译失败，已保留原文。")
      return result
    }
  })
}
