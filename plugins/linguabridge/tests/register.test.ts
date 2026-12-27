// Exercise the plugin through Claude Code's own Mod engine, offline.
import { describe, expect, test, tier } from 'claude-code/testing'

tier('user')

function translation(stdout: string, exitCode = 0) {
  return {value: {exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false}}
}

describe('register', () => {
  test('the next prompt handler only sees translated prose', async ($, on) => {
    const sent: string[] = []
    const inputs: string[] = []
    on('process.run', (_, e) => {
      inputs.push(e.init?.stdin ?? '')
      return translation('Check #42.')
    })
    on('prompt.submit', (_, e) => {
      sent.push(e.text)
      return {text: e.text}
    })
    await $.prompt.submit({text: '检查 #42', origin: {kind: 'composer'}, wait: false})
    expect(inputs).toEqual(['检查 #42'])
    expect(sent).toEqual(['Check #42.'])
  })

  test('a failed translation drops the prompt', async ($, on) => {
    const sent: string[] = []
    on('process.run', () => translation('', 2))
    on('prompt.submit', (_, e) => {
      sent.push(e.text)
      return {text: e.text}
    })
    const result = await $.prompt.submit({text: '检查 #42', origin: {kind: 'composer'}, wait: false})
    expect(sent).toEqual([])
    expect(result.drop).toContain('LinguaBridge')
  })

  test('a completed answer gets a display note', async ($, on) => {
    on('process.run', () => translation('检查完成。'))
    on('turn.complete', (_, e) => ({text: e.answer}))
    const result = await $.turn.complete({
      answer: 'The check is complete.', reason: 'answer', durationMs: 42, isAborted: false, turnId: 'test'
    })
    expect(result.text).toContain('检查完成。')
  })
})
