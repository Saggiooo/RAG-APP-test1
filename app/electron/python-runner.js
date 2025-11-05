import { spawn } from 'node:child_process'
import path from 'node:path'
import fs from 'node:fs'

let py = null
const PORT = 8765
export const getBackendUrl = () => `http://127.0.0.1:${PORT}`

export async function spawnPython() {
  if (py) return

  const backendPath = path.join(process.cwd(), 'backend')
  const candidate = process.platform === 'win32' ? 'python' : 'python3'

  // Log diagnostici
  console.log('[python] cwd:', process.cwd())
  console.log('[python] backendPath:', backendPath)

  // Controlla che esista backend/main.py
  const mainPy = path.join(backendPath, 'main.py')
  if (!fs.existsSync(mainPy)) {
    console.error('[python] ERRORE: backend/main.py non trovato a', mainPy)
    throw new Error('backend/main.py non trovato')
  }

  // Lancia uvicorn
  py = spawn(candidate, ['-m', 'uvicorn', 'main:app', `--port=${PORT}`], {
    cwd: backendPath,
    stdio: ['ignore', 'pipe', 'pipe']
  })

  py.stdout.on('data', (d) => {
    const line = d.toString()
    if (line.toLowerCase().includes('error')) console.error('[py:stdout]', line.trim())
    else console.log('[py:stdout]', line.trim())
  })
  py.stderr.on('data', (d) => {
    console.error('[py:stderr]', d.toString().trim())
  })

  py.on('error', (err) => {
    console.error('[python] spawn error:', err)
  })

  py.on('exit', (code, signal) => {
    console.error('[python] exited with', { code, signal })
    py = null
  })
}

export function killPython() {
  if (py) {
    try { py.kill('SIGTERM') } catch {}
    py = null
  }
}
