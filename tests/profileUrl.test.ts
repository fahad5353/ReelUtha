import { describe, expect, it } from 'vitest';
import { parseProfileUrl, validateNickname } from '../src/utils/profileUrl';

describe('parseProfileUrl', () => {
  it('parses YouTube /videos and /shorts strictly', () => {
    const v = parseProfileUrl('https://youtube.com/@lahorediary/videos');
    expect(v).toEqual({
      ok: true,
      platform: 'youtube',
      handle: 'lahorediary',
      tab: 'Videos',
      canonicalUrl: 'https://www.youtube.com/@lahorediary/videos',
    });

    const s = parseProfileUrl('youtube.com/@northbound/shorts');
    expect(s).toEqual({
      ok: true,
      platform: 'youtube',
      handle: 'northbound',
      tab: 'Shorts',
      canonicalUrl: 'https://www.youtube.com/@northbound/shorts',
    });
  });

  it('requests tab choice for bare YouTube channel URL', () => {
    const res = parseProfileUrl('https://www.youtube.com/@Google');
    expect(res).toEqual({
      ok: false,
      needsTabChoice: true,
      platform: 'youtube',
      handle: 'Google',
      baseUrl: 'https://www.youtube.com/@Google',
    });
  });

  it('parses Instagram profile and reels scope', () => {
    const p = parseProfileUrl('https://instagram.com/lahore.reels');
    expect(p.ok).toBe(true);
    if (p.ok) expect(p.tab).toBe('Posts');

    const r = parseProfileUrl('https://www.instagram.com/lahore.reels/reels/');
    expect(r.ok).toBe(true);
    if (r.ok) expect(r.tab).toBe('Reels');
  });

  it('parses TikTok profile and rejects unsupported hosts', () => {
    const t = parseProfileUrl('https://www.tiktok.com/@citybeats');
    expect(t.ok).toBe(true);
    if (t.ok) expect(t.handle).toBe('citybeats');

    const fb = parseProfileUrl('https://facebook.com/somepage');
    expect(fb.ok).toBe(false);
  });
});

describe('validateNickname', () => {
  it('rejects Windows invalid chars and reserved names', () => {
    expect(validateNickname('Lahore Diary')).toBeNull();
    expect(validateNickname('Bad:Name')).not.toBeNull();
    expect(validateNickname('CON')).not.toBeNull();
    expect(validateNickname('Name.')).not.toBeNull();
  });
});
