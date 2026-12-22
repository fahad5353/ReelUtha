import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { ProfileGroup, SourceAccount } from '../types';
import { displayName, parseProfileUrl, validateNickname } from '../utils/profileUrl';
import { PlatformBadge } from './Icons';

export type MenuMode = 'menu' | 'edit' | 'replace' | 'delete_sub' | 'delete_main' | 'delete_group';

interface AnchoredMenuProps {
  anchorEl: HTMLButtonElement;
  group: ProfileGroup;
  source: SourceAccount;
  sourceIndex: number;
  onClose: (restoreFocus?: boolean) => void;
  onEditNickname: (sourceId: number, nickname: string) => Promise<void>;
  onMoveSub: (groupId: number, sourceId: number, direction: 'up' | 'down') => Promise<void>;
  onReplaceMain: (
    groupId: number,
    payload: { canonicalUrl: string; platform: string; tab: string; handle: string; nickname: string }
  ) => Promise<void>;
  onDeleteSub: (groupId: number, sourceId: number) => Promise<void>;
  onDeleteMain: (
    groupId: number,
    options: {
      promoteSourceId?: number;
      replacement?: { canonicalUrl: string; platform: string; tab: string; handle: string; nickname: string };
      deleteGroup?: boolean;
    }
  ) => Promise<void>;
  onDeleteGroup: (groupId: number) => Promise<void>;
  onSetGroupMode: (groupId: number, mode: 'latest_n' | 'all_sources') => Promise<void>;
}

export function AnchoredMenu({
  anchorEl,
  group,
  source,
  sourceIndex,
  onClose,
  onEditNickname,
  onMoveSub,
  onReplaceMain,
  onDeleteSub,
  onDeleteMain,
  onDeleteGroup,
  onSetGroupMode,
}: AnchoredMenuProps) {
  const popRef = useRef<HTMLDivElement>(null);
  const isMain = sourceIndex === 0;
  const subs = group.sources.slice(1);
  const [mode, setMode] = useState<MenuMode>('menu');
  const [nick, setNick] = useState(source.nickname || '');
  const [urlInput, setUrlInput] = useState('');
  const [needsTab, setNeedsTab] = useState<{ baseUrl: string; handle: string } | null>(null);
  const [promoteId, setPromoteId] = useState<number>(subs[0]?.id ?? 0);
  const [deleteMainAction, setDeleteMainAction] = useState<'promote' | 'replace' | 'delete_group'>(
    subs.length > 0 ? 'promote' : 'replace'
  );
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const reposition = () => {
    const pop = popRef.current;
    if (!pop) return;
    const r = anchorEl.getBoundingClientRect();
    const popW = pop.offsetWidth;
    const popH = pop.offsetHeight;
    const left = Math.max(6, Math.min(window.innerWidth - popW - 6, r.right - popW));
    const spaceBelow = window.innerHeight - r.bottom - 10;
    const top =
      spaceBelow < popH && r.top - popH - 6 >= 6
        ? r.top - popH - 6
        : Math.max(6, Math.min(window.innerHeight - popH - 6, r.bottom + 6));
    pop.style.left = `${left}px`;
    pop.style.top = `${top}px`;
  };

  useLayoutEffect(() => {
    reposition();
  });

  useEffect(() => {
    const onPointerDown = (e: PointerEvent) => {
      const target = e.target as Node;
      if (popRef.current && !popRef.current.contains(target) && !anchorEl.contains(target)) {
        onClose(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose(true);
      }
    };
    const onScrollOrResize = () => {
      onClose(false);
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    window.addEventListener('resize', onScrollOrResize);
    window.addEventListener('scroll', onScrollOrResize, true);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('resize', onScrollOrResize);
      window.removeEventListener('scroll', onScrollOrResize, true);
    };
  }, [anchorEl, onClose]);

  useEffect(() => {
    const firstFocusable = popRef.current?.querySelector<HTMLElement>('input, select, button:not(:disabled)');
    firstFocusable?.focus({ preventScroll: true });
  }, [mode]);

  const handleSaveNickname = async (e: React.FormEvent) => {
    e.preventDefault();
    const err = validateNickname(nick);
    if (err) {
      setError(err);
      return;
    }
    setBusy(true);
    setError('');
    try {
      await onEditNickname(source.id, nick.trim());
      onClose(true);
    } catch (ex) {
      setError(ex instanceof Error ? ex.message : 'Failed to save nickname.');
    } finally {
      setBusy(false);
    }
  };

  const resolveUrlAndSubmit = async (chosenTab?: 'videos' | 'shorts') => {
    const rawUrl = chosenTab && needsTab ? `${needsTab.baseUrl}/${chosenTab}` : urlInput;
    const parsed = parseProfileUrl(rawUrl);
    if (!parsed.ok) {
      if (parsed.needsTabChoice) {
        setNeedsTab({ baseUrl: parsed.baseUrl, handle: parsed.handle });
        setError('');
        return;
      }
      setError(parsed.error);
      return;
    }
    const nickErr = validateNickname(nick);
    if (nickErr) {
      setError(nickErr);
      return;
    }
    setBusy(true);
    setError('');
    try {
      if (mode === 'replace') {
        await onReplaceMain(group.id, {
          canonicalUrl: parsed.canonicalUrl,
          platform: parsed.platform,
          tab: parsed.tab,
          handle: parsed.handle,
          nickname: nick.trim(),
        });
      } else if (mode === 'delete_main') {
        await onDeleteMain(group.id, {
          replacement: {
            canonicalUrl: parsed.canonicalUrl,
            platform: parsed.platform,
            tab: parsed.tab,
            handle: parsed.handle,
            nickname: nick.trim(),
          },
        });
      }
      onClose(true);
    } catch (ex) {
      setError(ex instanceof Error ? ex.message : 'Could not update profile.');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmDeleteMain = async () => {
    if (deleteMainAction === 'replace') {
      await resolveUrlAndSubmit();
      return;
    }
    setBusy(true);
    setError('');
    try {
      if (deleteMainAction === 'promote') {
        await onDeleteMain(group.id, { promoteSourceId: promoteId });
      } else {
        await onDeleteMain(group.id, { deleteGroup: true });
      }
      onClose(true);
    } catch (ex) {
      setError(ex instanceof Error ? ex.message : 'Failed to delete.');
    } finally {
      setBusy(false);
    }
  };

  const isWide = mode !== 'menu';

  return (
    <div
      ref={popRef}
      className={`pop ${isWide ? 'wide-pop' : ''}`}
      role="dialog"
      aria-label={`Manage ${displayName(source)}`}
    >
      {mode === 'menu' && (
        <div>
          <button
            type="button"
            className="menu-item"
            onClick={() => {
              setNick(source.nickname || '');
              setError('');
              setMode('edit');
            }}
          >
            Edit nickname
          </button>

          {!isMain ? (
            <>
              {sourceIndex > 1 && (
                <button
                  type="button"
                  className="menu-item"
                  onClick={async () => {
                    await onMoveSub(group.id, source.id, 'up');
                    onClose(true);
                  }}
                >
                  Move up
                </button>
              )}
              {sourceIndex < group.sources.length - 1 && (
                <button
                  type="button"
                  className="menu-item"
                  onClick={async () => {
                    await onMoveSub(group.id, source.id, 'down');
                    onClose(true);
                  }}
                >
                  Move down
                </button>
              )}
              <button
                type="button"
                className="menu-item danger"
                onClick={() => {
                  setError('');
                  setMode('delete_sub');
                }}
              >
                Delete sub-profile
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                className="menu-item"
                onClick={async () => {
                  const nextMode = group.mode === 'all_sources' ? 'latest_n' : 'all_sources';
                  await onSetGroupMode(group.id, nextMode);
                  onClose(true);
                }}
              >
                {group.mode === 'all_sources' ? 'Switch to Backup mode' : 'Switch to All-sources mode'}
              </button>
              <button
                type="button"
                className="menu-item"
                onClick={() => {
                  setUrlInput('');
                  setNeedsTab(null);
                  setNick(source.nickname || '');
                  setError('');
                  setMode('replace');
                }}
              >
                Replace main profile
              </button>
              <button
                type="button"
                className="menu-item"
                onClick={() => {
                  setUrlInput('');
                  setNeedsTab(null);
                  setNick('');
                  setPromoteId(subs[0]?.id ?? 0);
                  setDeleteMainAction(subs.length > 0 ? 'promote' : 'replace');
                  setError('');
                  setMode('delete_main');
                }}
              >
                Delete main profile
              </button>
              <button
                type="button"
                className="menu-item danger"
                onClick={() => {
                  setError('');
                  setMode('delete_group');
                }}
              >
                Delete entire profile
              </button>
            </>
          )}
        </div>
      )}

      {mode === 'edit' && (
        <form className="pop-form" onSubmit={handleSaveNickname}>
          <h4>Edit nickname</h4>
          <div className="person">
            <PlatformBadge platform={source.platform} />
            <div>
              <b>{displayName(source)}</b>
              <small>@{source.handle}</small>
            </div>
          </div>
          <label>
            Nickname (optional)
            <input
              value={nick}
              onChange={(e) => setNick(e.target.value)}
              placeholder="Use social username"
            />
          </label>
          {error && <div className="error-text" role="alert">{error}</div>}
          <div className="pop-actions">
            <button type="button" className="btn lite" onClick={() => onClose(true)}>
              Cancel
            </button>
            <button type="submit" className="btn go" disabled={busy}>
              Save
            </button>
          </div>
        </form>
      )}

      {mode === 'replace' && (
        <form
          className="pop-form"
          onSubmit={(e) => {
            e.preventDefault();
            void resolveUrlAndSubmit();
          }}
        >
          <h4>Replace main profile</h4>
          <label>
            New profile link
            <input
              value={urlInput}
              onChange={(e) => {
                setUrlInput(e.target.value);
                setNeedsTab(null);
              }}
              placeholder="https://youtube.com/@name/videos"
            />
          </label>
          {needsTab && (
            <div className="tab-choice">
              <small>Choose a tab for @{needsTab.handle}:</small>
              <button type="button" className="btn" onClick={() => void resolveUrlAndSubmit('videos')}>
                Videos
              </button>
              <button type="button" className="btn" onClick={() => void resolveUrlAndSubmit('shorts')}>
                Shorts
              </button>
            </div>
          )}
          <label>
            Nickname (optional)
            <input
              value={nick}
              onChange={(e) => setNick(e.target.value)}
              placeholder="Use social username"
            />
          </label>
          <small>All sub-profiles and history will stay.</small>
          {error && <div className="error-text" role="alert">{error}</div>}
          <div className="pop-actions">
            <button type="button" className="btn lite" onClick={() => onClose(true)}>
              Cancel
            </button>
            <button type="submit" className="btn go" disabled={busy}>
              Replace
            </button>
          </div>
        </form>
      )}

      {mode === 'delete_sub' && (
        <div className="pop-form">
          <h4>Delete sub-profile?</h4>
          <div className="person">
            <PlatformBadge platform={source.platform} />
            <div>
              <b>{displayName(source)}</b>
              <small>@{source.handle} · {source.tab}</small>
            </div>
          </div>
          <small>Only this sub-profile link will be removed. Saved files and history will stay.</small>
          {error && <div className="error-text" role="alert">{error}</div>}
          <div className="pop-actions">
            <button type="button" className="btn lite" onClick={() => onClose(true)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn go"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                try {
                  await onDeleteSub(group.id, source.id);
                  onClose(true);
                } catch (ex) {
                  setError(ex instanceof Error ? ex.message : 'Failed to delete.');
                  setBusy(false);
                }
              }}
            >
              Delete
            </button>
          </div>
        </div>
      )}

      {mode === 'delete_main' && (
        <div className="pop-form">
          <h4>Delete main profile?</h4>
          <div className="person">
            <PlatformBadge platform={source.platform} />
            <div>
              <b>{displayName(source)}</b>
              <small>@{source.handle}</small>
            </div>
          </div>
          {subs.length > 0 ? (
            <>
              <label>
                Action
                <select
                  value={deleteMainAction}
                  onChange={(e) => setDeleteMainAction(e.target.value as 'promote' | 'replace')}
                >
                  <option value="promote">Choose a sub-profile as new main</option>
                  <option value="replace">Enter a replacement profile link</option>
                </select>
              </label>
              {deleteMainAction === 'promote' && (
                <label>
                  New main profile
                  <select value={promoteId} onChange={(e) => setPromoteId(Number(e.target.value))}>
                    {subs.map((s) => (
                      <option key={s.id} value={s.id}>
                        {displayName(s)} (@{s.handle})
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </>
          ) : (
            <label>
              Action
              <select
                value={deleteMainAction}
                onChange={(e) => setDeleteMainAction(e.target.value as 'replace' | 'delete_group')}
              >
                <option value="replace">Enter a replacement profile link</option>
                <option value="delete_group">Delete entire profile group</option>
              </select>
            </label>
          )}

          {deleteMainAction === 'replace' && (
            <>
              <label>
                Replacement link
                <input
                  value={urlInput}
                  onChange={(e) => {
                    setUrlInput(e.target.value);
                    setNeedsTab(null);
                  }}
                  placeholder="https://youtube.com/@name/videos"
                />
              </label>
              {needsTab && (
                <div className="tab-choice">
                  <small>Choose a tab for @{needsTab.handle}:</small>
                  <button type="button" className="btn" onClick={() => void resolveUrlAndSubmit('videos')}>
                    Videos
                  </button>
                  <button type="button" className="btn" onClick={() => void resolveUrlAndSubmit('shorts')}>
                    Shorts
                  </button>
                </div>
              )}
              <label>
                Nickname (optional)
                <input value={nick} onChange={(e) => setNick(e.target.value)} placeholder="Use social username" />
              </label>
            </>
          )}

          <small>Saved videos and download history will stay.</small>
          {error && <div className="error-text" role="alert">{error}</div>}
          <div className="pop-actions">
            <button type="button" className="btn lite" onClick={() => onClose(true)}>
              Cancel
            </button>
            <button type="button" className="btn go" disabled={busy} onClick={() => void handleConfirmDeleteMain()}>
              Delete
            </button>
          </div>
        </div>
      )}

      {mode === 'delete_group' && (
        <div className="pop-form">
          <h4>Delete entire profile?</h4>
          <div className="person">
            <PlatformBadge platform={source.platform} />
            <div>
              <b>{displayName(source)}</b>
              <small>{subs.length} sub-profile{subs.length === 1 ? '' : 's'} will also be removed</small>
            </div>
          </div>
          <small>Saved videos and download history will stay.</small>
          {error && <div className="error-text" role="alert">{error}</div>}
          <div className="pop-actions">
            <button type="button" className="btn lite" onClick={() => onClose(true)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn go"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                try {
                  await onDeleteGroup(group.id);
                  onClose(true);
                } catch (ex) {
                  setError(ex instanceof Error ? ex.message : 'Failed to delete.');
                  setBusy(false);
                }
              }}
            >
              Delete
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
