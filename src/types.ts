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
  enabled?: boolean;
  qty?: number;
  customGroupNames?: string[];
  lastTitle?: string | null;
  lastStatus?: string | null;
  lastScannedAt?: string | null;
  lastScanError?: string | null;
}

export interface ProfileGroup {
  id: number;
  mode?: 'latest_n' | 'all_sources';
  lastSummary?: string;
  fallbackToFirst?: boolean;
  sources: SourceAccount[]; // index 0 = main, 1..n = subs
  error?: ErrorItem | null;
  contributingSubs?: string[];
}

export interface ErrorItem {
  id?: number;
  runId?: string;
  runAt?: string;
  groupId: number;
  groupName: string;
  sourceHandle: string;
  sourceTab: SourceTab;
  reason: string;
  kind: 'unreachable' | 'partial' | 'empty' | 'tab_mismatch' | 'storage';
  occurredAt?: string;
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
  singleOutputFolder: string;
  bulkOutputFolder?: string;
  downloadQuality?: string;
  cookiesFile?: string;
  tiktokCookiesFile?: string;
  cookiesBrowser?: string;
  qty: number;
}

export interface VideoFormatOption {
  formatId: string;
  label: string;
  ext: string;
  height: number;
  sizeBytes: number;
  sizeText: string;
  hasAudio: boolean;
}

export interface SingleVideoInfo {
  platform: Platform;
  mediaId: string;
  title: string;
  handle: string;
  canonicalUrl: string;
  duration: number;
  options: VideoFormatOption[];
}

export interface DownloadProgress {
  running: boolean;
  groupId?: number;
  currentGroup?: string;
  currentItem?: string;
  completed: number;
  total: number;
  percent?: number;
  speed?: string;
  message?: string;
}

export interface CustomGroup {
  id: number;
  name: string;
  lastSummary?: string;
  fallbackToFirst?: boolean;
  profileGroups: ProfileGroup[];
  sources: SourceAccount[];
}

export interface AppState {
  settings: AppSettings;
  groups: ProfileGroup[];
  customGroups: CustomGroup[];
  errors: ErrorItem[];
  history: HistoryItem[];
  progress: DownloadProgress;
}
