// All suites run against an ephemeral, loopback-only app with fake imports.
const { chromium } = require('playwright-core')
const { spawn } = require('node:child_process')
const { once } = require('node:events')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')

module.exports = async function withBrowser(mode, test) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'arxterrace-ui-'))
  let browser, server
  try {
    server = spawn(process.env.PYTHON || 'python3', [
      '-B', path.join(__dirname, 'browser_server.py'), mode, tmp,
    ], { cwd: tmp, stdio: ['ignore', 'pipe', 'inherit'] })
    const [line] = await Promise.race([
      once(server.stdout, 'data'),
      once(server, 'exit').then(([code]) => { throw Error('Offline server exited with ' + code) }),
    ])
    const port = Number(line.toString().trim())
    if (!Number.isInteger(port) || port < 1) throw Error('Invalid test server port')
    const url = 'http://127.0.0.1:' + port
    browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome' })
    async function newPage(options) {
      const page = await browser.newPage(options)
      await page.context().route('**/*', route => new URL(route.request().url()).origin === url
        ? route.continue() : route.abort())
      return page
    }
    await test(newPage, url)
  } finally {
    if (browser) await browser.close()
    if (server?.pid && server.exitCode === null && server.signalCode === null) {
      const exited = once(server, 'exit')
      server.kill()
      await exited
    }
    fs.rmSync(tmp, { recursive: true, force: true })
  }
}
