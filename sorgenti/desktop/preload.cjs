const {contextBridge, ipcRenderer} = require('electron');
contextBridge.exposeInMainWorld('coco', {
  call: (name, ...args) => ipcRenderer.invoke(name, ...args),
  on: (channel, fn) => ipcRenderer.on(channel, (_event, payload) => fn(payload))
});
