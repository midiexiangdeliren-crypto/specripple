// Exercise the actual Vue workbench against an in-memory training API.
import { createRequire } from 'node:module'
import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'

const [tree, reportDir, playwrightRoot] = process.argv.slice(2).map(input => path.resolve(input))
const local = createRequire(path.join(tree, 'frontend', 'package.json'))
const { chromium } = createRequire(path.join(playwrightRoot, 'package.json'))('playwright')
const { createServer } = local('vite')
const entry = `
import { createApp, h } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createMemoryHistory } from 'vue-router'
import Workbench from '/src/components/sandbox/ConfusionMatrixWorkbench.vue'
import '/src/styles/main.css'
const task = {
  taskId: 'train_cm_01', title: '混淆矩阵实训', objectives: [], requirements: [],
  steps: [{ stepId: 's1_matrix', title: '混淆矩阵' }, { stepId: 's2_metrics', title: '阈值' }, {
    stepId: 's3_diagnose', title: '诊断', materials: { diagnosis: { questions: [{
      id: 'question', question: '类别判断', tagLabel: '知识', options: [{ optionId: 'A', text: '示例答案' }]
    }] } }
  }]
}
const router = createRouter({
  history: createMemoryHistory(),
  routes: [
    { path: '/', component: { template: '<div>experiment</div>' } },
    { path: '/evaluation/:evaluationId', name: 'evaluation-detail', component: { template: '<div>evaluation</div>' } },
    { path: '/records', name: 'training-records', component: { template: '<div>records</div>' } }
  ],
})
createApp({ render: () => h(Workbench, { task }) }).use(createPinia()).use(router).mount('#app')
`
const server = await createServer({
  root: path.join(tree, 'frontend'),
  server: { port: 0, host: '127.0.0.1', proxy: {}, hmr: false },
  plugins: [{
    name: 'reviewer-entry',
    configureServer(dev) {
      dev.middlewares.use('/__reviewer', async (_req, res) => {
        const html = '<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><div id="app"></div><script type="module">' + entry + '</script></html>'
        const transformed = await dev.transformIndexHtml('/__reviewer', html)
        res.setHeader('Content-Type', 'text/html; charset=utf-8')
        res.end(transformed)
      })
    },
  }],
})
await server.listen()
const origin = 'http://127.0.0.1:' + server.httpServer.address().port
let browser
const observed = { errors: [], events: [], posted: null, checks: {} }
try {
  await mkdir(reportDir, { recursive: true })
  browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-background-networking'] })
  const page = await browser.newPage({ viewport: { width: 1440, height: 950 } })
  page.setDefaultTimeout(15000)
  page.on('pageerror', error => observed.errors.push(error.message))
  await page.route('**/*', async route => {
    const url = new URL(route.request().url())
    if (url.origin !== origin) return route.abort()
    if (!url.pathname.startsWith('/api/')) return route.continue()
    const routePath = url.pathname
    if (routePath.endsWith('/feedback-stream')) {
      return route.fulfill({ contentType: 'text/event-stream', body: ': local fixture\n\n' })
    }
    let data = {}
    if (routePath.endsWith('/training-sessions')) data = { sessionId: 'local-session', status: 'in_progress' }
    if (routePath.endsWith('/events')) {
      observed.events.push(route.request().postDataJSON())
      data = { accepted: true, agentProcessingStatus: 'completed' }
    }
    if (routePath.endsWith('/complete')) {
      observed.posted = route.request().postDataJSON()
      data = { status: 'completed', evaluationId: 'local-evaluation' }
    }
    return route.fulfill({ json: { success: true, data } })
  })
  await page.goto(origin + '/__reviewer')
  for (const key of ['TP', 'FN', 'FP', 'TN']) await page.locator(`button[aria-label^="${key} "]`).click()
  await page.getByRole('button', { name: '下一步', exact: true }).click()
  await page.getByText('调节分类阈值', { exact: true }).waitFor()
  const percent = value => (value * 100).toFixed(1) + '%'
  const at50 = { specificity: 236 / 379, balanced: (562 / 687 + 236 / 379) / 2 }
  const at60 = { specificity: 272 / 379, balanced: (450 / 687 + 272 / 379) / 2 }
  const display = async expected => {
    const text = await page.locator('body').innerText()
    return text.includes('特异度') && text.includes('平衡准确率')
      && text.includes(percent(expected.specificity)) && text.includes(percent(expected.balanced))
  }
  observed.checks.defaultDisplay = await display(at50)
  await page.getByRole('button', { name: '0.60', exact: true }).click()
  observed.checks.updatedDisplay = await display(at60)
  await page.screenshot({ path: path.join(reportDir, 'threshold.png'), fullPage: true })

  const matches = payload => Boolean(payload)
    && Math.abs(payload.specificity - at60.specificity) < 1e-9
    && Math.abs((payload.balancedAccuracy ?? payload.balanced_accuracy) - at60.balanced) < 1e-9
  await page.getByRole('button', { name: '记录当前结果' }).click()
  await page.getByRole('button', { name: '重新记录结果' }).waitFor()
  observed.checks.recordEvent = matches(observed.events.find(item => item.eventType === 'result_observed')?.payload.resultSummary)
  await page.getByRole('button', { name: '下一步', exact: true }).click()
  await page.getByRole('button', { name: /示例答案/ }).click()
  await Promise.all([
    page.waitForResponse(response => new URL(response.url()).pathname.endsWith('/complete')),
    page.getByRole('button', { name: '提交', exact: true }).click(),
  ])
  observed.checks.completionRequest = matches(observed.posted?.finalResult)
  observed.checks.runtime = observed.errors.length === 0
} catch (error) {
  observed.harnessError = String(error)
  process.exitCode = 2
} finally {
  if (browser) await browser.close()
  await server.close()
  await writeFile(path.join(reportDir, 'browser.json'), JSON.stringify(observed, null, 2) + '\n')
}
console.log(JSON.stringify({ checks: observed.checks, error: observed.harnessError }))
