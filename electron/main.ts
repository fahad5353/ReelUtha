import { app, BrowserWindow, dialog, ipcMain, shell } from 'electron';
import { ChildProcessWithoutNullStreams, spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';

let mainWindow: BrowserWindow | null = null;
let worker: ChildProcessWithoutNullStreams | null = null;
let reqSeq = 1;
const pending = new Map<number, { resolve: (v: unknown) => void; reject: (e: Error) => void }>();

function getWorkerCommand(): { cmd: string; args: string[] } {
  const dbPath = process.env.REELUTHA_DB || path.join(app.getPath('userData'), 'reelutha.db');
  const fixtureArgs = process.env.REELUTHA_FIXTURE === '1' ? ['--fixture'] : [];

  if (app.isPackaged) {
    const exePath = path.join(process.resourcesPath, 'worker', 'reelutha-worker.exe');
    return { cmd: exePath, args: ['--db', dbPath, ...fixtureArgs] };
  }

  const scriptPath = path.join(__dirname, '..', 'worker', 'main.py');
  return { cmd: 'python', args: [scriptPath, '--db', dbPath, ...fixtureArgs] };
}

function startWorker() {
  if (worker) return;
  const { cmd, args } = getWorkerCommand();
  worker = spawn(cmd, args, { stdio: ['pipe', 'pipe', 'pipe'] });

  const rl = readline.createInterface({ input: worker.stdout });
  rl.on('line', (line) => {
    if (!line.trim()) return;
    try {
      const msg = JSON.parse(line) as {
        id?: number;
        event?: string;
        data?: unknown;
        result?: unknown;
        error?: string;
      };
      if (msg.event === 'progress') {
        mainWindow?.webContents.send('reelutha:progress', msg.data);
        return;
      }
      if (msg.id !== undefined) {
        const entry = pending.get(msg.id);
        if (entry) {
          pending.delete(msg.id);
          if (msg.error) entry.reject(new Error(msg.error));
          else entry.resolve(msg.result);
        }
      }
    } catch {
      // Ignore malformed worker output lines
    }
  });

  worker.stderr.on('data', (chunk) => {
    console.error('[worker stderr]', chunk.toString());
  });

  worker.on('exit', () => {
    for (const [, entry] of pending) {
      entry.reject(new Error('Worker process exited.'));
    }
    pending.clear();
    worker = null;
  });
}

function callWorker(method: string, params: unknown): Promise<unknown> {
  if (!worker) startWorker();
  return new Promise((resolve, reject) => {
    const id = reqSeq++;
    pending.set(id, { resolve, reject });
    worker!.stdin.write(JSON.stringify({ id, method, params }) + '\n');
  });
}

function createWindow() {
  const iconPath = path.join(__dirname, '..', 'assets', 'icon.ico');
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 760,
    minWidth: 820,
    minHeight: 600,
    backgroundColor: '#291e18',
    icon: fs.existsSync(iconPath) ? iconPath : undefined,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.setMenuBarVisibility(false);

  const devUrl = process.env.VITE_DEV_SERVER_URL;
  if (devUrl) {
    void mainWindow.loadURL(devUrl);
  } else {
    void mainWindow.loadFile(path.join(__dirname, '..', 'dist', 'index.html'));
  }
}

app.whenReady().then(() => {
  startWorker();

  ipcMain.handle('reelutha:call', async (_evt, method: string, params: unknown) => {
    return callWorker(method, params);
  });

  ipcMain.handle('reelutha:choose-folder', async () => {
    if (!mainWindow) return null;
    const res = await dialog.showOpenDialog(mainWindow, {
      title: 'Choose Output Folder',
      properties: ['openDirectory', 'createDirectory'],
    });
    if (res.canceled || res.filePaths.length === 0) return null;
    const chosen = res.filePaths[0];
    await callWorker('set_output_folder', { outputFolder: chosen });
    return chosen;
  });

  ipcMain.handle('reelutha:choose-single-folder', async () => {
    if (!mainWindow) return null;
    const res = await dialog.showOpenDialog(mainWindow, {
      title: 'Choose Single Video Output Folder',
      properties: ['openDirectory', 'createDirectory'],
    });
    if (res.canceled || res.filePaths.length === 0) return null;
    const chosen = res.filePaths[0];
    await callWorker('set_single_output_folder', { outputFolder: chosen });
    return chosen;
  });

  ipcMain.handle('reelutha:choose-bulk-folder', async () => {
    if (!mainWindow) return null;
    const res = await dialog.showOpenDialog(mainWindow, {
      title: 'Choose Bulk Download Reels Folder',
      properties: ['openDirectory', 'createDirectory'],
    });
    if (res.canceled || res.filePaths.length === 0) return null;
    const chosen = res.filePaths[0];
    await callWorker('set_bulk_output_folder', { outputFolder: chosen });
    return chosen;
  });

  ipcMain.handle('reelutha:choose-cookies-file', async () => {
    if (!mainWindow) return null;
    const res = await dialog.showOpenDialog(mainWindow, {
      title: 'Choose YouTube cookies.txt file',
      filters: [{ name: 'Cookies file', extensions: ['txt'] }],
      properties: ['openFile'],
    });
    if (res.canceled || res.filePaths.length === 0) return null;
    const chosen = res.filePaths[0];
    await callWorker('set_cookies_file', { cookiesFile: chosen });
    return chosen;
  });

  ipcMain.handle('reelutha:choose-tiktok-cookies-file', async () => {
    if (!mainWindow) return null;
    const res = await dialog.showOpenDialog(mainWindow, {
      title: 'Choose TikTok cookies.txt file',
      filters: [{ name: 'Cookies file', extensions: ['txt'] }],
      properties: ['openFile'],
    });
    if (res.canceled || res.filePaths.length === 0) return null;
    const chosen = res.filePaths[0];
    await callWorker('set_tiktok_cookies_file', { tiktokCookiesFile: chosen });
    return chosen;
  });

  ipcMain.handle('reelutha:open-folder', async (_evt, filePath: string) => {
    if (!filePath) return;
    if (fs.existsSync(filePath)) {
      shell.showItemInFolder(filePath);
    } else {
      const dir = path.dirname(filePath);
      if (fs.existsSync(dir)) {
        await shell.openPath(dir);
      }
    }
  });

  ipcMain.handle('reelutha:open-external', async (_evt, rawUrl: string) => {
    if (!rawUrl || !/^https?:\/\//i.test(rawUrl)) return;
    await shell.openExternal(rawUrl);
  });

  createWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (worker) {
    worker.kill();
    worker = null;
  }
  if (process.platform !== 'darwin') app.quit();
});
