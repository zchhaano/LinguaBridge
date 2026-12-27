// Run with Node.js 20+. This script never calls Claude or a network service.
import assert from "node:assert/strict"
import test from "node:test"
import {register} from "../plugins/linguabridge/hooks/register.mjs"
const hooks = {}
const catches = {}
register((name, fn) => {
  hooks[name] = fn
  return {catch(handler) { catches[name] = handler }}
})
function fixture(output, code = 0) {
  const submitted = [], calls = []
  const host = {plugin: {root: "/test plugin"}, process: {
    async run(argv, init) {
      calls.push({argv,init})
      if (output instanceof Error) throw output
      return {exitCode:code,stdout:output}
    }
  }, ui:{log(){}}}
  const submit = (text,extra = {}) => hooks["prompt.submit"](
    host,{text,origin:{kind:"composer"},wait:false,...extra}, e => {
      submitted.push(e)
      return {text:e.text}
    })
  const finish = (answer,extra = {}) => hooks["turn.complete"](
    host,{reason:"answer",answer,...extra}, e=>({text:e.answer}))
  return {submit,finish,submitted,calls}
}
test("replaces text in place and forwards no original", async () => {
  const t = fixture("Review #42.")
  const extra = {attachments:[{id:"file"}],context:["Project rules"],wait:true}
  await t.submit("检查 #42",extra)
  assert.deepEqual(t.submitted,[{text:"Review #42.",origin:{kind:"composer"},...extra}])
  assert.equal(t.calls[0].init.stdin,"检查 #42")
  assert.equal(t.calls[0].argv.at(-1),"en")
})
test("English requests pass through unmodified",async ()=>{
  const t=fixture("unused")
  assert.equal((await t.submit("Check it")).text,"Check it")
  assert.equal(t.calls.length,0)
})
test("failed, blank and mixed-language translations are blocked",async ()=>{
  for(const [value,status] of [["",0],["review 中文",0],["failed",2],[new Error("timeout"),0]]) {
    const t=fixture(value,status)
    assert.ok((await t.submit("测试")).drop)
    assert.equal(t.submitted.length,0)
  }
  assert.ok(catches["prompt.submit"]({}, {}, {called:false}).drop)
})
test("no unsupported slash or hidden rewrites",async ()=>{
  const t=fixture("unused")
  assert.ok((await t.submit("/review 改动",{command:{}})).drop)
  assert.ok((await t.submit("指令",{isMeta:true})).drop)
  assert.equal(t.submitted.length,0)
})
test("display-only translation on the main answer",async ()=>{
  const t=fixture("没有改动。")
  assert.equal((await t.finish("No changes.")).text,"中文译文\n\n没有改动。")
  assert.equal(t.calls[0].argv.at(-1),"zh")
  assert.equal((await t.finish("Skipped",{agentId:"worker"})).text,"Skipped")
  assert.equal((await t.finish("Skipped",{reason:"aborted"})).text,"Skipped")
  assert.equal(t.calls.length,1)
  assert.equal(t.submitted.length,0)
})
test("failed display translation leaves original",async ()=>{
  assert.equal((await fixture("",2).finish("Hello")).text,"Hello")
})
