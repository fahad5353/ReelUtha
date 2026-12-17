import type { Platform, SourceTab } from '../types';

export interface ParsedProfileUrl {
  ok: true;
  platform: Platform;
  handle: string;
  tab: SourceTab;
  canonicalUrl: string;
  needsTabChoice?: false;
}

export interface NeedsTabChoice {
  ok: false;
  needsTabChoice: true;
  platform: 'youtube';
  handle: string;
  baseUrl: string;
}

export interface ParseError {
  ok: false;
  needsTabChoice?: false;
  error: string;
}

export type ParseProfileResult = ParsedProfileUrl | NeedsTabChoice | ParseError;

const ALLOWED_HOSTS: Record<string, Platform> = {
  'youtube.com': 'youtube',
  'www.youtube.com': 'youtube',
  'm.youtube.com': 'youtube',
  'instagram.com': 'instagram',
  'www.instagram.com': 'instagram',
  'm.instagram.com': 'instagram',
  'tiktok.com': 'tiktok',
  'www.tiktok.com': 'tiktok',
  'm.tiktok.com': 'tiktok',
};

export function parseProfileUrl(raw: string): ParseProfileResult {
  const trimmed = raw.trim();
  if (!trimmed) {
    return { ok: false, error: 'Enter a YouTube, Instagram, or TikTok profile link.' };
  }

  const withProto = /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
  let url: URL;
  try {
    url = new URL(withProto);
  } catch {
    return { ok: false, error: 'Enter a valid profile link.' };
  }

  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    return { ok: false, error: 'Only HTTPS profile links are supported.' };
  }

  const platform = ALLOWED_HOSTS[url.hostname.toLowerCase()];
  if (!platform) {
    return { ok: false, error: 'Only YouTube, Instagram, and TikTok profiles are supported.' };
  }

  const parts = url.pathname.split('/').filter(Boolean);
  if (!parts.length) {
    return { ok: false, error: 'Enter a profile link, not the home page.' };
  }

  if (platform === 'youtube') {
    let basePath = '';
    let handle = '';
    let tabPart = '';

    if (parts[0].startsWith('@')) {
      handle = parts[0].slice(1);
      basePath = `/@${handle}`;
      tabPart = (parts[1] || '').toLowerCase();
    } else if (['channel', 'c', 'user'].includes(parts[0].toLowerCase()) && parts[1]) {
      handle = parts[1];
      basePath = `/${parts[0].toLowerCase()}/${parts[1]}`;
      tabPart = (parts[2] || '').toLowerCase();
    } else {
      return { ok: false, error: 'Enter a YouTube channel link like youtube.com/@name/videos.' };
    }

    if (!handle) {
      return { ok: false, error: 'Could not read the YouTube channel handle.' };
    }

    if (!tabPart) {
      return {
        ok: false,
        needsTabChoice: true,
        platform: 'youtube',
        handle,
        baseUrl: `https://www.youtube.com${basePath}`,
      };
    }

    if (tabPart !== 'videos' && tabPart !== 'shorts') {
      return { ok: false, error: 'Choose a YouTube tab. End the link with /videos or /shorts.' };
    }

    const tab: SourceTab = tabPart === 'videos' ? 'Videos' : 'Shorts';
    return {
      ok: true,
      platform: 'youtube',
      handle,
      tab,
      canonicalUrl: `https://www.youtube.com${basePath}/${tabPart}`,
    };
  }

  if (platform === 'instagram') {
    const rawUser = parts[0].replace(/^@/, '');
    if (!rawUser || ['p', 'reel', 'reels', 'stories', 'explore'].includes(rawUser.toLowerCase())) {
      return { ok: false, error: 'Enter an Instagram profile link, not a single post.' };
    }
    const second = (parts[1] || '').toLowerCase();
    if (second && second !== 'reels') {
      return { ok: false, error: 'Check the Instagram profile link.' };
    }
    const tab: SourceTab = second === 'reels' ? 'Reels' : 'Posts';
    return {
      ok: true,
      platform: 'instagram',
      handle: rawUser,
      tab,
      canonicalUrl: second === 'reels'
        ? `https://www.instagram.com/${rawUser}/reels/`
        : `https://www.instagram.com/${rawUser}/`,
    };
  }

  // TikTok
  const rawUser = parts[0].replace(/^@/, '');
  if (!rawUser || parts[1]?.toLowerCase() === 'video') {
    return { ok: false, error: 'Enter a TikTok profile link, not a single video.' };
  }
  return {
    ok: true,
    platform: 'tiktok',
    handle: rawUser,
    tab: 'Posts',
    canonicalUrl: `https://www.tiktok.com/@${rawUser}`,
  };
}

export function validateNickname(nick: string): string | null {
  const trimmed = nick.trim();
  if (!trimmed) return null;
  if (/[<>:"/\\|?*]/.test(trimmed)) {
    return 'Nickname cannot contain < > : " / \\ | ? *';
  }
  if (/[. ]$/.test(trimmed)) {
    return 'Nickname cannot end with a dot or space.';
  }
  const upper = trimmed.toUpperCase();
  if (/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$/.test(upper)) {
    return 'That name is reserved on Windows. Choose another nickname.';
  }
  return null;
}

export function displayName(source: { nickname?: string; handle: string }): string {
  return source.nickname?.trim() ? source.nickname.trim() : `@${source.handle}`;
}
