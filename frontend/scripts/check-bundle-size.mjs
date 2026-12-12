/**
 * 构建产物体积预算。
 *
 * 目标不是追求最小，而是防止已完成的拆分被悄悄回退：
 * - 最大单 chunk 700 KB：ECharts 按需注册后约 645 KB，留出小步增长空间；
 *   超过说明又把重库打回某个页面或重新全量引入。
 * - 入口 index chunk 400 KB：首屏同步加载，必须保持轻。
 * - 全部 JS 4.3 MB：页面 chunk 的懒加载总量，防止路由级代码分割失效。
 *
 * 先在 frontend 下执行 `pnpm build`，再运行 `pnpm check:bundle`。
 */
import { readdir, stat } from 'node:fs/promises'
import { join } from 'node:path'

const ASSETS_DIR = join(process.cwd(), 'dist', 'assets')
const KB = 1024
const BUDGETS = {
  largest: 700 * KB,
  total: 4300 * KB,
  entry: 400 * KB,
}

function kib(bytes) {
  return `${(bytes / KB).toFixed(1)} KB`
}

const names = (await readdir(ASSETS_DIR)).filter((name) => name.endsWith('.js'))
if (names.length === 0) {
  console.error(`未找到 JS 产物: ${ASSETS_DIR} (先执行 pnpm build)`)
  process.exit(1)
}

const files = await Promise.all(
  names.map(async (name) => ({ name, bytes: (await stat(join(ASSETS_DIR, name))).size })),
)
files.sort((a, b) => b.bytes - a.bytes)

const total = files.reduce((sum, file) => sum + file.bytes, 0)
const entry = files.find((file) => /^index-.*\.js$/.test(file.name))
const failures = []

if (files[0].bytes > BUDGETS.largest) {
  failures.push(`最大 chunk ${files[0].name} = ${kib(files[0].bytes)}，超出预算 ${kib(BUDGETS.largest)}`)
}
if (total > BUDGETS.total) {
  failures.push(`JS 总量 ${kib(total)}，超出预算 ${kib(BUDGETS.total)}`)
}
if (!entry) {
  failures.push('找不到入口 chunk (index-*.js)，无法校验首屏体积')
} else if (entry.bytes > BUDGETS.entry) {
  failures.push(`入口 ${entry.name} = ${kib(entry.bytes)}，超出预算 ${kib(BUDGETS.entry)}`)
}

console.log(`JS 文件: ${files.length} 个，总量 ${kib(total)}`)
for (const file of files.slice(0, 5)) {
  console.log(`  ${file.name.padEnd(44)} ${kib(file.bytes)}`)
}

if (failures.length > 0) {
  console.error('\n体积预算未通过:')
  for (const failure of failures) console.error(`- ${failure}`)
  process.exit(1)
}

console.log('\n体积预算通过。')
