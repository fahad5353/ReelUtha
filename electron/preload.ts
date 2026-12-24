import { contextBridge, ipcRenderer } from 'electron';

const api = {
  getState: () => ipcRenderer.invoke('reelutha:call', 'get_state', {}),
  chooseFolder: () => ipcRenderer.invoke('reelutha:choose-folder'),
  chooseSingleFolder: () => ipcRenderer.invoke('reelutha:choose-single-folder'),
  chooseBulkFolder: () => ipcRenderer.invoke('reelutha:choose-bulk-folder'),
  chooseCookiesFile: () => ipcRenderer.invoke('reelutha:choose-cookies-file'),
  clearCookiesFile: () => ipcRenderer.invoke('reelutha:call', 'set_cookies_file', { cookiesFile: '' }),
  chooseTiktokCookiesFile: () => ipcRenderer.invoke('reelutha:choose-tiktok-cookies-file'),
  clearTiktokCookiesFile: () =>
    ipcRenderer.invoke('reelutha:call', 'set_tiktok_cookies_file', { tiktokCookiesFile: '' }),
  clearAllErrors: () => ipcRenderer.invoke('reelutha:call', 'clear_all_errors', {}),
  setCookiesBrowser: (cookiesBrowser: string) =>
    ipcRenderer.invoke('reelutha:call', 'set_cookies_browser', { cookiesBrowser }),
  resetDownloadCache: () => ipcRenderer.invoke('reelutha:call', 'reset_download_cache', {}),
  setQty: (qty: number) => ipcRenderer.invoke('reelutha:call', 'set_qty', { qty }),
  setDownloadQuality: (quality: string) =>
    ipcRenderer.invoke('reelutha:call', 'set_download_quality', { quality }),
  addMainProfile: (input: unknown) => ipcRenderer.invoke('reelutha:call', 'add_main_profile', input),
  addSubProfile: (groupId: number, input: unknown) =>
    ipcRenderer.invoke('reelutha:call', 'add_sub_profile', { groupId, ...(input as object) }),
  editNickname: (sourceId: number, nickname: string) =>
    ipcRenderer.invoke('reelutha:call', 'edit_nickname', { sourceId, nickname }),
  moveSubProfile: (groupId: number, sourceId: number, direction: 'up' | 'down') =>
    ipcRenderer.invoke('reelutha:call', 'move_sub_profile', { groupId, sourceId, direction }),
  replaceMainProfile: (groupId: number, input: unknown) =>
    ipcRenderer.invoke('reelutha:call', 'replace_main_profile', { groupId, ...(input as object) }),
  deleteSubProfile: (groupId: number, sourceId: number) =>
    ipcRenderer.invoke('reelutha:call', 'delete_sub_profile', { groupId, sourceId }),
  deleteMainProfile: (groupId: number, options: unknown) =>
    ipcRenderer.invoke('reelutha:call', 'delete_main_profile', { groupId, ...(options as object) }),
  deleteGroup: (groupId: number) =>
    ipcRenderer.invoke('reelutha:call', 'delete_group', { groupId }),
  setGroupMode: (groupId: number, mode: 'latest_n' | 'all_sources') =>
    ipcRenderer.invoke('reelutha:call', 'set_group_mode', { groupId, mode }),
  setGroupFallback: (groupId: number, fallbackToFirst: boolean) =>
    ipcRenderer.invoke('reelutha:call', 'set_group_fallback', { groupId, fallbackToFirst }),
  setCustomGroupFallback: (customGroupId: number, fallbackToFirst: boolean) =>
    ipcRenderer.invoke('reelutha:call', 'set_custom_group_fallback', { customGroupId, fallbackToFirst }),
  setSourceEnabled: (sourceId: number, enabled: boolean) =>
    ipcRenderer.invoke('reelutha:call', 'set_source_enabled', { sourceId, enabled }),
  setSourceQty: (sourceId: number, qty: number) =>
    ipcRenderer.invoke('reelutha:call', 'set_source_qty', { sourceId, qty }),
  mergeGroups: (groupIds: number[]) =>
    ipcRenderer.invoke('reelutha:call', 'merge_groups', { groupIds }),
  createCustomGroup: (name: string) =>
    ipcRenderer.invoke('reelutha:call', 'create_custom_group', { name }),
  renameCustomGroup: (customGroupId: number, name: string) =>
    ipcRenderer.invoke('reelutha:call', 'rename_custom_group', { customGroupId, name }),
  deleteCustomGroup: (customGroupId: number) =>
    ipcRenderer.invoke('reelutha:call', 'delete_custom_group', { customGroupId }),
  setCustomGroupMembers: (customGroupId: number, sourceIds: number[]) =>
    ipcRenderer.invoke('reelutha:call', 'set_custom_group_members', { customGroupId, sourceIds }),
  setCustomGroupProfiles: (customGroupId: number, profileGroupIds: number[]) =>
    ipcRenderer.invoke('reelutha:call', 'set_custom_group_profiles', { customGroupId, profileGroupIds }),
  splitGroup: (groupId: number) =>
    ipcRenderer.invoke('reelutha:call', 'split_group', { groupId }),
  startCustomGroupDownload: (customGroupIds: number[], qty: number, outputFolder: string) =>
    ipcRenderer.invoke('reelutha:call', 'start_custom_group_download', { customGroupIds, qty, outputFolder }),
  startDownload: (groupIds: number[], qty: number, outputFolder: string) =>
    ipcRenderer.invoke('reelutha:call', 'start_download', { groupIds, qty, outputFolder }),
  retryGroup: (groupId: number, qty: number, outputFolder: string) =>
    ipcRenderer.invoke('reelutha:call', 'retry_group', { groupId, qty, outputFolder }),
  retryGroups: (groupIds: number[], qty: number, outputFolder: string) =>
    ipcRenderer.invoke('reelutha:call', 'retry_groups', { groupIds, qty, outputFolder }),
  stopDownload: () => ipcRenderer.invoke('reelutha:call', 'stop_download', {}),
  inspectSingleVideo: (url: string) =>
    ipcRenderer.invoke('reelutha:call', 'inspect_single_video', { url }),
  downloadSingleVideo: (payload: unknown) =>
    ipcRenderer.invoke('reelutha:call', 'download_single_video', payload),
  downloadBulkReels: (urls: string[], outputFolder: string) =>
    ipcRenderer.invoke('reelutha:call', 'download_bulk_reels', { urls, outputFolder }),
  openFolder: (filePath: string) => ipcRenderer.invoke('reelutha:open-folder', filePath),
  openExternal: (url: string) => ipcRenderer.invoke('reelutha:open-external', url),
  onProgress: (cb: (progress: unknown) => void) => {
    const handler = (_evt: Electron.IpcRendererEvent, data: unknown) => cb(data);
    ipcRenderer.on('reelutha:progress', handler);
    return () => ipcRenderer.removeListener('reelutha:progress', handler);
  },
};

contextBridge.exposeInMainWorld('reelutha', api);
