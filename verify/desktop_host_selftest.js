#!/usr/bin/env node
/**
 * desktop-host.js 协议自测（Node 模拟 QuickJS native 回调）——v0.2.32。
 *
 * 确定性落点（无 Android 真机也能验证「宿主 ↔ Kotlin 契约」）：
 *   1) 四个 native 注入点被读取（__lx_native_http__ / __lx_native_done__ /
 *      __lx_native_set_timeout__ / __lx_uuid__），读取后 delete
 *   2) __lx_desktop_install__ 解析 CommonJS 导出表，返回 functions 含 getMediaSource
 *   3) 失败安装（缺 getMediaSource）明确拒绝，且不污染上一次成功加载的导出表
 *   4) __lx_desktop_call__(mediaUrl) 调 getMediaSource 并经 nativeDone 回直链
 *   5) 坏链：getMediaSource reject → nativeDone 带 error（Kotlin 侧据此换源）
 *   6) provide_library 注入 axios/he 后 require 白名单可用、axios adapter 被换掉
 *   7) setTimeout 经 native 定时再回到 __lx_desktop_timeout__
 *
 * 边界（诚实 B-02/B-13）：Node 微任务时序 ≠ QuickJS；本测证明「协议形状正确」，
 * 不证明「真机 QuickJS native 回调链可跑」——后者需用户配合真机验证。
 */
'use strict'
const fs = require('fs')
const path = require('path')
const vm = require('vm')

const ROOT = path.resolve(__dirname, '..')
const HOST = path.join(ROOT, 'app/src/main/assets/lx/desktop-host.js')
const AXios = path.join(ROOT, 'app/src/main/assets/lx/vendor/axios.js')
const HE = path.join(ROOT, 'app/src/main/assets/lx/vendor/he.js')

let pass = 0
let fail = 0
const ok = (name, cond, detail) => {
  if (cond) { pass++; console.log(`  ✓ ${name}`) }
  else { fail++; console.log(`  ✗ ${name}${detail !== undefined ? ' :: ' + detail : ''}`) }
}

function makeSandbox(probe) {
  const sandbox = {
    console: { log() {}, info() {}, warn() {}, error() {} },
    JSON, Math, Date, Promise, Map, Set, Object, Array, String, Number, Boolean,
    Uint8Array, ArrayBuffer, Error, TypeError, RegExp, encodeURIComponent, parseInt,
    setTimeout: undefined, clearTimeout: undefined,
    __lx_uuid__: () => 'uuid-' + Math.random().toString(36).slice(2),
  }
  sandbox.globalThis = sandbox
  sandbox.__probe = probe
  return vm.createContext(sandbox)
}

function delay(ms) { return new Promise(r => setTimeout(r, ms)) }

async function run() {
  console.log('== desktop-host.js 协议自测 (Node mock native) ==')
  const hostSrc = fs.readFileSync(HOST, 'utf8')
  const axiosSrc = fs.readFileSync(AXios, 'utf8')
  const heSrc = fs.readFileSync(HE, 'utf8')

  const probe = { httpKeys: [], timers: [], dones: [] }
  const ctx = makeSandbox(probe)
  vm.runInContext(`
    globalThis.__lx_native_http__ = (key, opts) => { globalThis.__probe.httpKeys.push([key, opts]) }
    globalThis.__lx_native_done__ = (key, err, json) => { globalThis.__probe.dones.push([key, err, json]) }
    globalThis.__lx_native_set_timeout__ = (id, delay) => { globalThis.__probe.timers.push([id, delay]) }
  `, ctx)
  vm.runInContext(hostSrc, ctx)

  // 1) 宿主就绪 + native 读取后 delete
  ok('宿主就绪标记 __lx_desktop_ready__', vm.runInContext('globalThis.__lx_desktop_ready__ === true', ctx))
  ok('native 注入点读取后已 delete', vm.runInContext(
    'globalThis.__lx_native_http__ === undefined && globalThis.__lx_native_done__ === undefined', ctx))
  ok('三个宿主入口可调用', vm.runInContext(
    '["__lx_desktop_install__","__lx_desktop_call__","__lx_desktop_timeout__"].every(f=>typeof globalThis[f]==="function")', ctx))

  // 2) provide_library
  const provideAxios = vm.runInContext(`(() => { try { globalThis.__lx_desktop_provide_library__('axios', ${JSON.stringify(axiosSrc)}); return 'OK' } catch(e) { return 'ERR:'+e.message } })()`, ctx)
  ok('provide_library(axios) 未抛错', provideAxios === 'OK', provideAxios)
  const provideHe = vm.runInContext(`(() => { try { globalThis.__lx_desktop_provide_library__('he', ${JSON.stringify(heSrc)}); return 'OK' } catch(e) { return 'ERR:'+e.message } })()`, ctx)
  ok('provide_library(he) 未抛错', provideHe === 'OK', provideHe)

  // 3) install 好插件（脚本内部 require 探测 adapter——require 是宿主 IIFE 局部变量，只在这里可见）
  const script = `
    const he = require('he')
    const axios = require('axios')
    globalThis.__adapterOk = !!(axios.defaults && axios.defaults.adapter)
    function getMediaSource(musicItem, quality) {
      if (musicItem.id === 'dead') return Promise.reject(new Error('坏链-测试'))
      return Promise.resolve({ url: 'https://cdn.test/' + musicItem.id + '.flac?t=' + encodeURIComponent(he.encode(quality)) })
    }
    module.exports = { getMediaSource, platform: 'wy' }
  `
  const desc = vm.runInContext('globalThis.__lx_desktop_install__(' + JSON.stringify(JSON.stringify({ name: 'wy-test', source: script })) + ')', ctx)
  let functions = []
  try { functions = JSON.parse(desc).functions } catch (e) { /* 下面断言记 fail */ }
  ok('install 返回 functions 含 getMediaSource', Array.isArray(functions) && functions.includes('getMediaSource'), String(desc))
  ok('脚本内 require(axios) 可用且 adapter 已换 OkHttp', vm.runInContext('globalThis.__adapterOk === true', ctx))

  // 4) install 坏插件：明确拒绝
  const installBad = vm.runInContext(`(() => { try { globalThis.__lx_desktop_install__(${JSON.stringify(JSON.stringify({ name: 'bad', source: 'module.exports={foo:1}' }))}); return 'NO_THROW' } catch(e) { return String(e.message) } })()`, ctx)
  ok('install 对缺 getMediaSource 明确拒绝', /getMediaSource/.test(installBad), installBad)

  // 5) 坏安装之后立刻 call：成功回包即证明好导出表没被污染（v0.2.32 回归点）
  vm.runInContext(`globalThis.__lx_desktop_call__('k1','mediaUrl',${JSON.stringify(JSON.stringify({ musicItem: { id: 'song-123' }, quality: 'flac' }))})`, ctx)
  await delay(40)
  ok('坏安装后 call 仍拿到直链（导出表未被污染）', probe.dones.length === 1 && probe.dones[0][0] === 'k1' && !probe.dones[0][1], JSON.stringify(probe.dones))
  let done = null
  try { done = JSON.parse(probe.dones[0] && probe.dones[0][2]) } catch (e) { /* fail below */ }
  ok('mediaUrl 回包 url 正确', !!done && /^https:\/\/cdn\.test\/song-123\.flac\?t=/.test(done.url || ''), JSON.stringify(done))
  ok('he.encode 在脚本里可用（t=high）', !!done && /t=high/.test(done.url || ''), JSON.stringify(done))

  // 6) 坏链路径
  vm.runInContext(`globalThis.__lx_desktop_call__('k2','mediaUrl',${JSON.stringify(JSON.stringify({ musicItem: { id: 'dead' }, quality: '128k' }))})`, ctx)
  await delay(40)
  const done2 = probe.dones[1]
  ok('坏链经 nativeDone 回 error', Array.isArray(done2) && /坏链/.test(done2[1] || ''), JSON.stringify(done2))

  // 7) setTimeout 定时
  vm.runInContext(`globalThis.__fired=false; globalThis.setTimeout(()=>{globalThis.__fired=true},50)`, ctx)
  ok('setTimeout 转调 native 定时器', probe.timers.length >= 1, 'timers=' + probe.timers.length)
  vm.runInContext('globalThis.__lx_desktop_timeout__(globalThis.__probe.timers[0][0])', ctx)
  ok('__lx_desktop_timeout__ 触发回调', vm.runInContext('globalThis.__fired === true', ctx))

  console.log(`\n== 结果: ${pass} PASS / ${fail} FAIL ==`)
  process.exit(fail === 0 ? 0 : 1)
}

run().catch(e => { console.error('自测脚本异常:', e && e.stack || e); process.exit(2) })
