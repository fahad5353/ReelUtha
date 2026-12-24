import React from 'react';
import type { Platform } from '../types';

export function ReelUthaLogo() {
  return (
    <div className="brand">
      <svg viewBox="0 0 100 88" aria-label="ReelUtha">
        <rect fill="#f56921" x="29" y="2" width="58" height="39" rx="10" />
        <path
          fill="#291e18"
          d="M50 11Q50 9 53 10L70 20Q73 22 70 24L53 34Q50 35 50 32Z"
        />
        <path
          fill="#ffefd7"
          d="M2 80Q12 46 33 47L63 50Q72 51 66 58Q60 64 39 60Q53 70 71 58L91 44Q101 40 98 49L65 76Q59 81 48 78L30 73Q24 72 7 85Q0 89 2 80Z"
        />
      </svg>
      <div>
        Reel<span>Utha</span>
      </div>
    </div>
  );
}

export function HeroCenter() {
  return (
    <div className="hero" aria-hidden="true">
      <div className="hero-line hero-line-left" />
      <div className="orb">
        <UiIcon name="download" size={21} />
      </div>
      <div className="hero-line hero-line-right" />
    </div>
  );
}

export function PlatformBadge({ platform }: { platform: Platform }) {
  const bg =
    platform === 'youtube'
      ? '#e42e30'
      : platform === 'instagram'
        ? 'linear-gradient(35deg,#ff922b,#df196d,#743be1)'
        : '#101118';

  return (
    <span className="social" style={{ background: bg }} title={platform}>
      <svg viewBox="0 0 24 24" fill="white" aria-hidden="true">
        {platform === 'youtube' && (
          <>
            <rect x="1" y="5" width="22" height="14" rx="5" />
            <path fill="#e42e30" d="M10 8v8l6-4Z" />
          </>
        )}
        {platform === 'instagram' && (
          <>
            <g stroke="white" strokeWidth="2" fill="none">
              <rect x="3" y="3" width="18" height="18" rx="5" />
              <circle cx="12" cy="12" r="4" />
            </g>
            <circle cx="17" cy="7" r="1.3" />
          </>
        )}
        {platform === 'tiktok' && (
          <path d="M13 2h4q0 5 5 5v4q-3 0-5-2v7a6.5 6.5 0 1 1-8-6v4a2.6 2.6 0 1 0 4 2Z" />
        )}
      </svg>
    </span>
  );
}

export function UiIcon({
  name,
  size = 17,
}: {
  name: 'download' | 'folder' | 'chevron-down' | 'chevron-up' | 'ellipsis' | 'stop' | 'external-link' | 'arrow-left' | 'pause' | 'play';
  size?: number;
}) {
  const paths: Record<string, string> = {
    download: 'M12 3v13m-6-6 6 6 6-6M3 16v5h18v-5',
    folder: 'M2 5h7l3 3h10v12H2Z',
    'chevron-down': 'M6 9l6 6 6-6',
    'chevron-up': 'M6 15l6-6 6 6',
    ellipsis: 'M4 12h.5M12 12h.5M20 12h.5',
    stop: 'M6 6h12v12H6z',
    'external-link': 'M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6M15 3h6v6M10 14L21 3',
    'arrow-left': 'M19 12H5m7-7-7 7 7 7',
    pause: 'M8 5v14M16 5v14',
    play: 'M7 4l13 8-13 8z',
  };

  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill={name === 'stop' ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  );
}
