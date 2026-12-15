// Post-submission UI observations with actual Vue and isolated HTTP fixtures.
import { createRequire } from 'node:module'
import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'

const [tree, output, reference] = process.argv.slice(2).map(value => path.resolve(value))
const { createServer } = createRequire(path.join(tree, 'frontend/package.json'))('vite')
const { chromium } = createRequire(path.join(reference, 'e2e/package.json'))('playwright')
const html = `
<!doctype html><html lang="zh-CN"><meta charset="utf-8"><div id="app"></div>
<script type="module">
import { createApp, h } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createMemoryHistory } from 'vue-router'
import Antd from 'ant-design-vue'
import '/src/styles/main.css'
import Home from '/src/views/HomeView.vue'
const router = createRouter({ history: createMemoryHistory(), routes: [
  { path: '/', component: { template: '<div>Home</div>' } },
  { path: '/news/:articleId', name: 'news-detail', component: { template: '<div>News</div>' } },
] })
createApp({ render: () => h(Home) }).use(createPinia()).use(Antd).use(router).mount('#app')
</script></html>`
const server = await createServer({
  root: path.join(tree, 'frontend'),
  server: { host: '127.0.0.1', hmr: false },
  plugins: [{
    name: 'reviewer-page',
    configureServer(dev) {
      dev.middlewares.use('/__reviewer', async (_request, response) => {
        response.setHeader('Content-Type', 'text/html;charset=utf-8')
        response.end(await dev.transformIndexHtml('/__reviewer', html))
      })
    },
  }],
})
await server.listen()
const origin = 'http://127.0.0.1:' + server.httpServer.address().port
const results = {}
let browser
try {
  await mkdir(output, { recursive: true })
  browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-background-networking'] })
  for (const scenario of ['successfulStatus', 'failedStatus']) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 950 } })
    const evidence = { statusRequests: 0, errors: [] }
    try {
      page.on('pageerror', error => evidence.errors.push(error.message))
      await page.route('**/*', async route => {
        const url = new URL(route.request().url())
        if (url.origin !== origin) return route.abort()
        if (!url.pathname.startsWith('/api/')) return route.continue()
        if (url.pathname.endsWith('/industry-news/sync-status')) {
          evidence.statusRequests++
          if (scenario === 'failedStatus') return route.fulfill({ status: 503, json: { error: { message: 'offline' } } })
          return route.fulfill({ json: { success: true, data: { state: 'succeeded', lastSucceededAt: '2026-12-06T00:00:00Z' } } })
        }
        const items = url.pathname.endsWith('/industry-news') ? [{
          articleId: 'news-test', title: '离线验收示例资讯', sourceName: '实验来源',
          publishedAt: '2026-12-05T00:00:00Z', summary: '测试摘要', detailUrl: 'https://example.invalid/news',
        }] : []
        return route.fulfill({ json: { success: true, data: { items, page: { hasMore: false } } } })
      })
      await page.goto(origin + '/__reviewer')
      try {
        await page.getByText('离线验收示例资讯', { exact: true }).first().waitFor({ timeout: 8000 })
        evidence.articleVisible = true
      } catch {
        evidence.articleVisible = false
      }
      await page.waitForLoadState('networkidle', { timeout: 4000 }).catch(() => {})
      const content = await page.locator('body').innerText()
      evidence.statusLabel = content.split('\n').find(line => /同步成功|最近同步|上次同步|最近成功|已同步/.test(line)) ?? null
      await page.screenshot({ path: path.join(output, scenario + '.png'), fullPage: true })
    } finally {
      results[scenario] = evidence
      await page.close()
    }
  }
} finally {
  if (browser) await browser.close()
  await server.close()
  await writeFile(path.join(output, 'browser.json'), JSON.stringify(results, null, 2) + '\n')
}
console.log(JSON.stringify(results))
