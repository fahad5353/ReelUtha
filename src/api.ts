import type { AppState, DownloadProgress, SingleVideoInfo } from './types';

export interface AddSourceInput {
  canonicalUrl: string;
  platform: string;
  tab: string;
  handle: string;
  nickname: string;
}

export interface DownloadSingleInput {
  url: string;
  formatId: string;
  hasAudio: boolean;
  mediaId: string;
  title: string;
  platform: string;
  handle: string;
  outputFolder: string;
}

export interface ReelUthaBridge {
  getState: () => Promise<AppState>;
  chooseFolder: () => Promise<string | null>;
  chooseSingleFolder: () => Promise<string | null>;
  chooseBulkFolder: () => Promise<string | null>;
  chooseCookiesFile: () => Promise<string | null>;
  clearCookiesFile: () => Promise<AppState>;
  chooseTiktokCookiesFile: () => Promise<string | null>;
  clearTiktokCookiesFile: () => Promise<AppState>;
  clearAllErrors: () => Promise<AppState>;
  setCookiesBrowser: (cookiesBrowser: string) => Promise<AppState>;
  resetDownloadCache: () => Promise<AppState>;
  setQty: (qty: number) => Promise<AppState>;
  setDownloadQuality: (quality: string) => Promise<AppState>;
  addMainProfile: (input: AddSourceInput) => Promise<AppState>;
  addSubProfile: (groupId: number, input: AddSourceInput) => Promise<AppState>;
  editNickname: (sourceId: number, nickname: string) => Promise<AppState>;
  moveSubProfile: (groupId: number, sourceId: number, direction: 'up' | 'down') => Promise<AppState>;
  replaceMainProfile: (groupId: number, input: AddSourceInput) => Promise<AppState>;
  deleteSubProfile: (groupId: number, sourceId: number) => Promise<AppState>;
  deleteMainProfile: (
    groupId: number,
    options: { promoteSourceId?: number; replacement?: AddSourceInput; deleteGroup?: boolean }
  ) => Promise<AppState>;
  deleteGroup: (groupId: number) => Promise<AppState>;
  setGroupMode: (groupId: number, mode: 'latest_n' | 'all_sources') => Promise<AppState>;
  setGroupFallback: (groupId: number, fallbackToFirst: boolean) => Promise<AppState>;
  setCustomGroupFallback: (customGroupId: number, fallbackToFirst: boolean) => Promise<AppState>;
  setSourceEnabled: (sourceId: number, enabled: boolean) => Promise<AppState>;
  setSourceQty: (sourceId: number, qty: number) => Promise<AppState>;
  mergeGroups: (groupIds: number[]) => Promise<{ state: AppState; groupId: number }>;
  createCustomGroup: (name: string) => Promise<{ state: AppState; customGroupId: number }>;
  renameCustomGroup: (customGroupId: number, name: string) => Promise<AppState>;
  deleteCustomGroup: (customGroupId: number) => Promise<AppState>;
  setCustomGroupMembers: (customGroupId: number, sourceIds: number[]) => Promise<AppState>;
  setCustomGroupProfiles: (customGroupId: number, profileGroupIds: number[]) => Promise<AppState>;
  splitGroup: (groupId: number) => Promise<AppState>;
  startCustomGroupDownload: (customGroupIds: number[], qty: number, outputFolder: string) => Promise<AppState>;
  startDownload: (groupIds: number[], qty: number, outputFolder: string) => Promise<AppState>;
  retryGroup: (groupId: number, qty: number, outputFolder: string) => Promise<AppState>;
  retryGroups: (groupIds: number[], qty: number, outputFolder: string) => Promise<AppState>;
  stopDownload: () => Promise<void>;
  inspectSingleVideo: (url: string) => Promise<SingleVideoInfo>;
  downloadSingleVideo: (payload: DownloadSingleInput) => Promise<{ state: AppState; filePath: string }>;
  downloadBulkReels: (
    urls: string[],
    outputFolder: string
  ) => Promise<{ state: AppState; saved: number; failed: { url: string; reason: string }[] }>;
  openFolder: (filePath: string) => Promise<void>;
  openExternal: (url: string) => Promise<void>;
  onProgress: (cb: (progress: DownloadProgress) => void) => () => void;
}

declare global {
  interface Window {
    reelutha?: ReelUthaBridge;
  }
}

export function getBridge(): ReelUthaBridge {
  if (window.reelutha) {
    return window.reelutha;
  }
  throw new Error('Desktop bridge is not available.');
}
