const { app, BrowserWindow } = require('electron')
const { spawn } = require('child_process')
const path = require('path')

let backendProcess = null
let mainWindow = null

function startBackend() {
  const rootDir = path.resolve(__dirname, '..')
  const pythonBin = process.platform === 'win32'
    ? path.join(rootDir, 'backend', '.venv', 'Scripts', 'python.exe')
    : path.join(rootDir, 'backend', '.venv', 'bin', 'python')

  backendProcess = spawn(
    pythonBin,
    ['-m', 'uvicorn', 'backend.app.main:app', '--host', '127.0.0.1', '--port', '8000'],
    { cwd: rootDir, stdio: 'inherit' }
  )
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 900,
    minHeight: 620,
    backgroundColor: '#090d16',
    title: 'Seen Telegram Pro',
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
    },
  })

  mainWindow.setMenuBarVisibility(false)
  setTimeout(() => {
    mainWindow.loadURL('http://127.0.0.1:8000')
  }, 1500)
}

app.whenReady().then(() => {
  startBackend()
  createWindow()
})

app.on('window-all-closed', () => {
  if (backendProcess) backendProcess.kill()
  if (process.platform !== 'darwin') app.quit()
})
