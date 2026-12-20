import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { spawn } from 'node:child_process'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'
import { chromium } from 'playwright-core'

const front = 'http://127.0.0.1:5180'
const back = 'http://127.0.0.1:8011'
const cognito = 'https://fogguard-fixture.auth.us-east-1.amazoncognito.com'
const frontendPath = fileURLToPath(new URL('..', import.meta.url))
const repoPath = fileURLToPath(new URL('../..', import.meta.url))
const commands = []
const tile = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aCPEAAAAASUVORK5CYII=', 'base64')
let browser

function start(command, args, cwd, env) {
  const child = spawn(command, args, { cwd, env: { ...process.env, ...env }, stdio: ['ignore', 'pipe', 'pipe'] })
  commands.push(child)
  const status = { child, output: '', error: null }
  for (const stream of [child.stdout, child.stderr]) {
    stream.on('data', chunk => { status.output = (status.output + chunk).slice(-4000) })
  }
  child.on('error', error => { status.error = error })
  return status
}

async function ready(url, server) {
  const deadline = Date.now() + 150_000
  while (Date.now() < deadline) {
    if (server.error || server.child.exitCode !== null) break
    try {
      if ((await fetch(url, { signal: AbortSignal.timeout(3000) })).ok) return
    } catch {
      // The development server is still starting.
    }
    await delay(200)
  }
  throw new Error('Test server failed at ' + url + '\n' + (server.error?.message ?? '') + server.output)
}

before(async () => {
  const api = start(process.env.FOGGUARD_TEST_PYTHON || 'python',
    ['-m', 'uvicorn', 'e2e_app:app', '--app-dir', 'tests', '--host', '127.0.0.1', '--port', '8011'],
    repoPath, { FOGGUARD_CORS_ORIGINS: JSON.stringify([front]) })
  const site = start(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '5180', '--strictPort'],
    frontendPath, {
      VITE_API_BASE_URL: back, VITE_COGNITO_DOMAIN: cognito, VITE_COGNITO_CLIENT_ID: 'fogguard-browser-fixture',
      VITE_COGNITO_REDIRECT_URI: front + '/assistant', VITE_MAP_TILE_URL: 'https://tiles.fogguard.test/{z}/{x}/{y}.png',
    })
  await Promise.all([ready(back + '/api/health', api), ready(front, site)])
  // Validate and load the real artifact before timing browser interactions.
  const modelResponse = await fetch(back + '/api/predict/model-info', { signal: AbortSignal.timeout(120_000) })
  assert.ok(modelResponse.ok, `Fixture model failed to load (HTTP ${modelResponse.status}): ${await modelResponse.text()}`)
  browser = await chromium.launch({ executablePath: process.env.FOGGUARD_TEST_CHROME })
})

after(async () => {
  await browser?.close()
  await Promise.all(commands.map(child => {
    if (child.exitCode !== null || !child.pid) return
    if (process.platform === 'win32') {
      return new Promise(resolve => spawn('taskkill', ['/pid', String(child.pid), '/t', '/f'], { stdio: 'ignore' }).on('close', resolve))
    }
    child.kill()
  }))
})

async function withPage(t, run) {
  const page = await browser.newPage({ viewport: { width: 1365, height: 900 } })
  t.after(() => page.close())
  page.setDefaultTimeout(40000)
  await page.route('https://tiles.fogguard.test/**', route => route.fulfill({ contentType: 'image/png', body: tile }))
  await page.route('https://fonts.googleapis.com/**', route => route.abort())
  return run(page)
}

test('route validates endpoints and renders deterministic scores at the selected passage time', async t => withPage(t, async page => {
  await page.goto(front + '/route-risk')
  await page.getByLabel('Destination', { exact: true }).fill('unlisted stop')
  await page.getByRole('button', { name: 'Analyze route' }).click()
  await page.getByRole('alert').getByText(/Choose a listed Colorado stop/).waitFor()
  await page.getByLabel('Destination', { exact: true }).fill('Idaho Springs')
  const [response] = await Promise.all([
    page.waitForResponse(result => result.url().endsWith('/api/routes/analyze') && result.request().method() === 'POST', { timeout: 50_000 }),
    page.getByRole('button', { name: 'Analyze route' }).click(),
  ])
  const responseBody = await response.text()
  assert.ok(response.ok(), `Route analysis returned HTTP ${response.status()}: ${responseBody}`)
  const result = JSON.parse(responseBody)
  await page.getByRole('heading', { name: 'Segment risk map' }).waitFor()
  await page.locator('.leaflet-interactive').first().waitFor()
  const windows = result.routes[0].departures
  assert.equal(windows.length, 3)
  assert.equal(windows[0].segments.length, 3)
  assert.ok(windows[0].score > windows[2].score)
  const departure = page.getByRole('list', { name: 'Departure risk comparison' }).getByRole('button').nth(2)
  await departure.click()
  assert.equal(await departure.getAttribute('aria-pressed'), 'true')
  await page.getByRole('button', { name: /Segment 2,/ }).click()
  await page.getByRole('heading', { name: 'Segment 2 of 3' }).waitFor()
  assert.ok((await page.locator('.route-detail-score').innerText()).includes(windows[2].segments[1].risk.score + '/100'))
  for (const width of [320, 375, 768]) {
    await page.setViewportSize({ width, height: 800 })
    await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth)
  }
}))

test('weather page uses the real local model and recovers from a structured failure', async t => withPage(t, async page => {
  await page.goto(front + '/weather')
  await page.getByRole('heading', { name: 'Held-out evaluation' }).waitFor()
  await page.getByText('Provider visibility', { exact: true }).waitFor()
  const prediction = page.waitForResponse(response => response.url().endsWith('/api/predict/fog') && response.ok())
  await page.getByRole('button', { name: 'Predict fog' }).click()
  const result = await (await prediction).json()
  assert.match(result.model_version, /fog-v1/)
  assert.equal(result.explanation.contributions.length, 8)
  await page.getByRole('heading', { name: 'Why this prediction?' }).waitFor()
  const cors = { 'Access-Control-Allow-Origin': front, 'Access-Control-Allow-Headers': 'content-type', 'Access-Control-Allow-Methods': 'POST, OPTIONS' }
  await page.route('**/api/predict/fog', route => route.request().method() === 'OPTIONS'
    ? route.fulfill({ status: 204, headers: cors })
    : route.fulfill({ status: 503, headers: cors, json: { detail: {
      code: 'model_unavailable', message: 'The trained fog model is unavailable.',
    } } }))
  await page.getByRole('button', { name: 'Predict fog' }).click()
  await page.getByRole('alert').getByText('The trained fog model is unavailable.').waitFor()
  assert.equal(await page.getByRole('heading', { name: 'Why this prediction?' }).count(), 0)
  await page.unroute('**/api/predict/fog')
  await page.getByRole('button', { name: 'Try again' }).click()
  await page.getByRole('heading', { name: 'Why this prediction?' }).waitFor()
}))

test('keyboard users can skip content chrome and close mobile navigation', async t => withPage(t, async page => {
  await page.goto(front + '/assistant')
  await page.getByRole('heading', { name: 'Cloud assistant offline' }).waitFor()
  await page.keyboard.press('Tab')
  assert.equal(await page.getByRole('link', { name: 'Skip to content' }).evaluate(node => node === document.activeElement), true)
  await page.keyboard.press('Enter')
  assert.equal(await page.getByRole('main').evaluate(node => node === document.activeElement), true)
  await page.setViewportSize({ width: 375, height: 800 })
  const trigger = page.getByRole('button', { name: 'Open menu' })
  await trigger.click()
  const close = page.locator('.sidebar-close')
  await page.waitForFunction(() => document.activeElement?.classList.contains('sidebar-close'))
  assert.equal(await close.isVisible(), true)
  await page.keyboard.press('Escape')
  assert.equal(await trigger.evaluate(node => node === document.activeElement), true)
}))

test('PKCE and assistant evidence lead to a confirmed monitoring action in the cloud fixture', async t => withPage(t, async page => {
  const now = new Date().toISOString()
  const cors = { 'Access-Control-Allow-Origin': front, 'Access-Control-Allow-Headers': 'authorization, x-fogguard-identity, content-type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' }
  let challenge = ''
  let subscribed = false
  await page.route(cognito + '/**', route => {
    const url = new URL(route.request().url())
    if (url.pathname === '/oauth2/authorize') {
      assert.equal(url.searchParams.get('code_challenge_method'), 'S256')
      challenge = url.searchParams.get('code_challenge')
      return route.fulfill({ status: 302, headers: { location: front + '/assistant?code=fixture&state=' + url.searchParams.get('state') } })
    }
    const body = new URLSearchParams(route.request().postData() ?? '')
    assert.equal(createHash('sha256').update(body.get('code_verifier')).digest('base64url'), challenge)
    return route.fulfill({ headers: cors, json: { access_token: 'client-fixture', id_token: 'identity-fixture', expires_in: 3600 } })
  })
  await page.route('**/api/assistant/status', route => route.fulfill({
    headers: cors, json: { agent_configured: true, monitoring_configured: true, sns_configured: true },
  }))
  await page.route('**/api/assistant/chat', route => {
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
    assert.equal(route.request().headers().authorization, 'Bearer client-fixture')
    return route.fulfill({ headers: cors, json: {
      status: 'answered', message: 'Review the monitoring draft.', model_id: 'contract-fixture',
      evidence: [{ id: 'e1', tool: 'manage_alerts', title: 'Alert management', status: 'ok',
        source: 'FogGuard monitoring', message: 'Denver to Golden.', as_of: now,
        details: { draft: { origin: 'Denver', destination: 'Golden' } } }],
    } })
  })
  await page.route('**/api/monitoring/journeys', route => {
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
    const journey = { id: 'fixture-journey', origin: 'Denver', destination: 'Golden', active: true, next_check_at: now, latest: null }
    if (route.request().method() === 'POST') {
      assert.equal(route.request().headers()['x-fogguard-identity'], 'identity-fixture')
      assert.equal(route.request().postDataJSON().destination, 'Golden')
      subscribed = true
      return route.fulfill({ status: 201, headers: cors, json: { ...journey, email_notifications: true } })
    }
    return route.fulfill({ headers: cors, json: subscribed ? [journey] : [] })
  })
  await page.route('**/api/monitoring/alerts', route => route.request().method() === 'OPTIONS'
    ? route.fulfill({ status: 204, headers: cors })
    : route.fulfill({ headers: cors, json: subscribed ? [{
      id: 'fixture-alert', route: 'Denver → Golden', status: 'published', score: 66,
      quality: 'complete', created_at: now, reason: 'Crossed the configured threshold.',
    }] : [] }))
  await page.goto(front + '/assistant')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByLabel('Your travel question').fill('Monitor Denver to Golden')
  await page.getByRole('button', { name: 'Send question' }).click()
  await page.getByRole('heading', { name: 'Tool activity' }).waitFor()
  await page.getByRole('button', { name: 'Use route in monitoring form' }).click()
  await page.getByRole('button', { name: 'Subscribe to route' }).click()
  await page.getByText(/Accepted by SNS/).waitFor()
}))

test('route evidence fallback compares backend departures without a cloud session', async t => withPage(t, async page => {
  await page.goto(front + '/assistant')
  await page.getByText('Forecast comparison without Bedrock').waitFor()
  await page.getByLabel('Evidence destination').fill('unlisted stop')
  await page.getByRole('button', { name: 'Compare departures' }).click()
  await page.getByRole('alert').getByText(/Choose a listed Colorado stop/).waitFor()
  await page.getByLabel('Evidence destination').fill('Idaho Springs')
  const [response] = await Promise.all([
    page.waitForResponse(result => result.url().endsWith('/api/routes/analyze') && result.request().method() === 'POST'),
    page.getByRole('button', { name: 'Compare departures' }).click(),
  ])
  assert.equal(response.status(), 200)
  const data = await response.json()
  const evidence = page.getByRole('article', { name: 'Route evidence results' })
  await evidence.waitFor()
  const rows = evidence.getByRole('listitem')
  assert.equal(await rows.count(), 3)
  for (const [index, window] of data.routes[0].departures.entries()) {
    const expected = window.score === null ? 'Unrated' : (window.data_quality === 'partial' ? '≥' : '') + window.score + '/100'
    assert.equal(await rows.nth(index).locator('strong').innerText(), expected)
  }
}))

