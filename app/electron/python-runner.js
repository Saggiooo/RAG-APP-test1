import { spawn } from 'node:child_process'
import path from 'node:path'
import fs from 'node:fs'
import { app } from 'electron'

let backendPy = null
let ragPy = null
const BACKEND_PORT = 8765
const RAG_PORT = 8906
export const getBackendUrl = () => `http://127.0.0.1:${BACKEND_PORT}`

function interpreterFor(directory, fallbacks = []) {
  const candidates = process.platform === 'win32'
    ? [path.join(directory, '.venv', 'Scripts', 'python.exe'), ...fallbacks, 'python']
    : [path.join(directory, '.venv', 'bin', 'python'), ...fallbacks, 'python3']
  return candidates.find(candidate => !candidate.includes(path.sep) || fs.existsSync(candidate)) || candidates.at(-1)
}

function attachLogs(child, label, onExit) {
  child.stdout.on('data', (d) => console.log(`[${label}:stdout]`, d.toString().trim()))
  child.stderr.on('data', (d) => console.error(`[${label}:stderr]`, d.toString().trim()))
  child.on('error', (err) => console.error(`[${label}] spawn error:`, err))
  child.on('exit', (code, signal) => {
    console.error(`[${label}] exited`, { code, signal })
    onExit()
  })
}

export async function spawnPython() {
  if (backendPy || ragPy) return

  const backendPath = path.join(process.cwd(), 'backend')
  const ragPath = path.join(process.cwd(), 'rag_providers', 'pipeline_rag')
  const legacyAgentPython = process.platform === 'win32'
    ? path.join(process.cwd(), 'rag_providers', 'old-provider', 'agent_rag', '.venv', 'Scripts', 'python.exe')
    : path.join(process.cwd(), 'rag_providers', 'old-provider', 'agent_rag', '.venv', 'bin', 'python')

  // Log diagnostici
  console.log('[python] cwd:', process.cwd())
  console.log('[python] backendPath:', backendPath)

  const mainPy = path.join(backendPath, 'main.py')
  const ragMainPy = path.join(ragPath, 'main.py')
  if (!fs.existsSync(mainPy) || !fs.existsSync(ragMainPy)) {
    throw new Error('backend/main.py o pipeline_rag/main.py non trovato')
  }

  const ragInterpreter = interpreterFor(ragPath, [legacyAgentPython])
  ragPy = spawn(ragInterpreter, ['-m', 'uvicorn', 'main:app', `--port=${RAG_PORT}`], {
    cwd: ragPath,
    env: { ...process.env, DATA_DIR: path.join(appDataPath(), 'rag-data') },
    stdio: ['ignore', 'pipe', 'pipe']
  })
  attachLogs(ragPy, 'rag', () => { ragPy = null })

  const backendInterpreter = interpreterFor(backendPath)
  backendPy = spawn(backendInterpreter, ['-m', 'uvicorn', 'main:app', `--port=${BACKEND_PORT}`], {
    cwd: backendPath,
    env: {
      ...process.env,
      DATA_DIR: path.join(appDataPath(), 'backend-data'),
      RAG_ENGINE_URL: `http://127.0.0.1:${RAG_PORT}`
    },
    stdio: ['ignore', 'pipe', 'pipe']
  })
  attachLogs(backendPy, 'backend', () => { backendPy = null })
}

export function killPython() {
  for (const child of [backendPy, ragPy]) {
    if (child) try { child.kill('SIGTERM') } catch {}
  }
  backendPy = null
  ragPy = null
}

function appDataPath() {
  const base = process.env.RAG_STUDIO_DATA_DIR
  if (base) return base
  return path.join(app.getPath('userData'), 'runtime')
}
