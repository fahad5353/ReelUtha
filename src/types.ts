export type Platform = 'youtube' | 'instagram' | 'tiktok';
export type SourceTab = 'Videos' | 'Shorts' | 'Reels' | 'Posts';

export interface SourceAccount {
  id: number;
  groupId: number;
  position: number;
  platform: Platform;
  tab: SourceTab;
  handle: string;
  canonicalUrl: string;
  nickname: string;
  lastTitle?: string | null;
  lastStatus?: string | null;
  lastScannedAt?: string | null;
  lastScanError?: string | null;
}

export interface ProfileGroup {
  id: number;
  sources: SourceAccount[]; // index 0 = main, 1..n = subs
  error?: ErrorItem | null;
  contributingSubs?: string[];
}

export interface ErrorItem {
  groupId: number;
  groupName: string;
  sourceHandle: string;
  sourceTab: SourceTab;
  reason: string;
  kind: 'unreachable' | 'partial' | 'empty' | 'tab_mismatch' | 'storage';
}

export interface HistoryItem {
  id: number;
  groupName: string;
  sourceHandle: string;
  sourcePlatform: Platform;
  sourceTab: SourceTab;
  title: string;
  mediaId: string;
  filePath: string;
  fileSha256: string;
  savedAt: string;
}

export interface AppSettings {
  outputFolder: string;
  qty: number;
}

export interface DownloadProgress {
  running: boolean;
  currentGroup?: string;
  currentItem?: string;
  completed: number;
  total: number;
  message?: string;
}

export interface AppState {
  settings: AppSettings;
  groups: ProfileGroup[];
  errors: ErrorItem[];
  history: HistoryItem[];
  progress: DownloadProgress;
}
