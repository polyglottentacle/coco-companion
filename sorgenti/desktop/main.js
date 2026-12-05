// Coco Desktop — finestra fantasma sopra la scrivania.
// Meccanica della finestra ricavata da RJ1107/desktop-pet (MIT): trasparente, sempre sopra,
// click-through ovunque tranne che sul corpo del gatto.
import {app, BrowserWindow, Tray, Menu, ipcMain, screen, nativeImage} from 'electron';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
// Senza questo, Windows smette di disegnare la finestra quando la crede coperta e il gatto si congela.
app.commandLine.appendSwitch('disable-features', 'CalculateNativeWinOcclusion');

let overlay, tray;
const command = payload => overlay?.webContents.send('command', payload);

function createOverlay() {
  const area = screen.getPrimaryDisplay().workArea;
  overlay = new BrowserWindow({
    ...area, transparent: true, frame: false, resizable: false, movable: false, minimizable: false,
    maximizable: false, fullscreenable: false, skipTaskbar: true, hasShadow: false, show: false,
    backgroundColor: '#00000000',
    webPreferences: {preload: path.join(here, 'preload.cjs'), contextIsolation: true, sandbox: true, backgroundThrottling: false}
  });
  overlay.setAlwaysOnTop(true, 'screen-saver');
  // I clic attraversano la finestra; la pagina la rende solida solo sopra il gatto.
  overlay.setIgnoreMouseEvents(true, {forward: true});
  overlay.loadFile(path.join(here, 'overlay.html'));
  overlay.once('ready-to-show', () => overlay.showInactive());
  overlay.on('closed', () => { overlay = null; });
}

// Un musetto di gatto disegnato nei pixel, così l'app non ha bisogno di file icona.
function catIcon(size = 32) {
  const px = Buffer.alloc(size * size * 4);
  const inHead = (x, y) => ((x - 16) / 10.5) ** 2 + ((y - 19) / 9.5) ** 2 <= 1;
  const inEar = (x, y, cx) => y >= 6 && y <= 14 && Math.abs(x - cx) <= (y - 5) * 0.75;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++)
    if (inHead(x, y) || inEar(x, y, 9) || inEar(x, y, 23)) px.set([83, 62, 23, 255], (y * size + x) * 4); // BGRA verde Coco
  return nativeImage.createFromBitmap(px, {width: size, height: size});
}

function buildTray() {
  tray = new Tray(catIcon());
  const refresh = () => {
    tray.setToolTip('Coco');
    tray.setContextMenu(Menu.buildFromTemplate([
      {label: 'Coco', enabled: false},
      {type: 'separator'},
      {label: overlay?.isVisible() ? 'Nascondi' : 'Mostra', click: () => { overlay?.isVisible() ? overlay.hide() : overlay?.showInactive(); refresh(); }},
      {label: 'Saluda', click: () => command({type: 'wave'})},
      {label: 'Duerme', click: () => command({type: 'sleep'})},
      {type: 'separator'},
      {label: 'Esci', click: () => app.quit()}
    ]));
  };
  refresh();
  // Un clic sull'icona riporta sempre Coco in vista, con un saluto.
  tray.on('click', () => { overlay?.showInactive(); refresh(); command({type: 'wave'}); });
  return refresh;
}

// Il pacchetto pet è UNICO: lo stesso di telefono e terminale (assets dell'app Android).
function loadPet() {
  const assets = path.resolve(here, '..', 'app', 'src', 'main', 'assets');
  const petDir = path.join(assets, 'pets', 'coco');
  const manifest = JSON.parse(fs.readFileSync(path.join(petDir, 'pet.json'), 'utf8'));
  const sheet = pathToFileURL(path.join(petDir, (manifest.spritesheetPath || 'spritesheet.webp').trim())).href;
  const voice = {};
  for (const name of ['saludo', 'aqui', 'recordatorio']) {
    const file = path.join(assets, 'voice', `${name}.mp3`);
    // Incorporati come data URL: il sandbox non può bloccarli e suonano sempre.
    if (fs.existsSync(file)) voice[name] = `data:audio/mpeg;base64,${fs.readFileSync(file).toString('base64')}`;
  }
  return {manifest, sheet, voice};
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => overlay?.showInactive());
  app.whenReady().then(() => {
    const refresh = buildTray();
    ipcMain.handle('pet:load', () => loadPet());
    ipcMain.handle('overlay:ignore', (_e, flag) => { overlay?.setIgnoreMouseEvents(Boolean(flag), {forward: true}); });
    ipcMain.handle('overlay:hide', () => { overlay?.hide(); refresh(); });
    ipcMain.handle('quit', () => app.quit());
    createOverlay();
    screen.on('display-metrics-changed', () => overlay?.setBounds(screen.getPrimaryDisplay().workArea));
  });
  app.on('window-all-closed', () => {}); // Coco vive nella tray
}
