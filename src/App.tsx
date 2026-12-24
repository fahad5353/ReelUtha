import React, { useCallback, useEffect, useState } from 'react';
import { getBridge } from './api';
import { AnchoredMenu } from './components/AnchoredMenu';
import { HeroCenter, PlatformBadge, ReelUthaLogo, UiIcon } from './components/Icons';
import type { AppState, DownloadProgress, ProfileGroup, SingleVideoInfo, SourceAccount, VideoFormatOption } from './types';
import { displayName, parseProfileUrl, validateNickname } from './utils/profileUrl';

type ActiveTab = 'Profiles' | 'Groups' | 'Single' | 'Bulk' | 'Errors' | 'History';

export function App() {
  const bridge = getBridge();
  const [state, setState] = useState<AppState | null>(null);
  const [tab, setTab] = useState<ActiveTab>('Profiles');
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const [linkDraft, setLinkDraft] = useState('');
  const [nickDraft, setNickDraft] = useState('');
  const [showAddNick, setShowAddNick] = useState(false);
  const [needsMainTab, setNeedsMainTab] = useState<{ baseUrl: string; handle: string } | null>(null);
  const [subFormGroupId, setSubFormGroupId] = useState<number | null>(null);
  const [subLinkDraft, setSubLinkDraft] = useState('');
  const [subNickDraft, setSubNickDraft] = useState('');
  const [subError, setSubError] = useState('');
  const [needsSubTab, setNeedsSubTab] = useState<{ baseUrl: string; handle: string } | null>(null);
  const [toast, setToast] = useState('');
  const [runLock, setRunLock] = useState(false);
  const [singleUrl, setSingleUrl] = useState('');
  const [singleInspecting, setSingleInspecting] = useState(false);
  const [singleInfo, setSingleInfo] = useState<SingleVideoInfo | null>(null);
  const [singleError, setSingleError] = useState('');
  const [singleSavedPath, setSingleSavedPath] = useState('');
  const [bulkUrlsText, setBulkUrlsText] = useState('');
  const [bulkError, setBulkError] = useState('');
  const [bulkResult, setBulkResult] = useState<{ saved: number; failed: { url: string; reason: string }[] } | null>(null);
  const [selectedCustomGroups, setSelectedCustomGroups] = useState<Set<number>>(new Set());
  const [selectedErrorGroupIds, setSelectedErrorGroupIds] = useState<Set<number>>(new Set());
  const [customGroupNameDraft, setCustomGroupNameDraft] = useState('');
  const [editingCustomGroupId, setEditingCustomGroupId] = useState<number | null>(null);
  const [openCustomGroupId, setOpenCustomGroupId] = useState<number | null>(null);
  const [menuTarget, setMenuTarget] = useState<{
    anchorEl: HTMLButtonElement;
    group: ProfileGroup;
    source: SourceAccount;
    sourceIndex: number;
  } | null>(null);

  const syncState = useCallback((next: AppState, selectNewGroupId?: number) => {
    setState(next);
    const validIds = new Set(next.groups.map((g) => g.id));
    setSelected((prev) => {
      const cleaned = new Set([...prev].filter((id) => validIds.has(id)));
      if (selectNewGroupId !== undefined) cleaned.add(selectNewGroupId);
      return cleaned;
    });
    setExpanded((prev) => {
      const cleaned = new Set([...prev].filter((id) => validIds.has(id)));
      if (selectNewGroupId !== undefined) cleaned.add(selectNewGroupId);
      return cleaned;
    });
    const validCustomIds = new Set((next.customGroups ?? []).map((cg) => cg.id));
    setSelectedCustomGroups((prev) => new Set([...prev].filter((id) => validCustomIds.has(id))));
    setOpenCustomGroupId((prev) => (prev !== null && validCustomIds.has(prev) ? prev : null));
  }, []);

  useEffect(() => {
    void bridge.getState().then((initial) => {
      syncState(initial);
    });
    const unsub = bridge.onProgress((progress: DownloadProgress) => {
      setState((prev) => (prev ? { ...prev, progress } : prev));
      if (progress.running) {
        setToast('');
      } else {
        setRunLock(false);
        if (progress.message) setToast(progress.message);
        void bridge.getState().then((fresh) => syncState(fresh));
      }
    });
    return unsub;
  }, [bridge, syncState]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(''), 60000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const handleChooseFolder = async () => {
    const picked = await bridge.chooseFolder();
    if (picked) {
      const fresh = await bridge.getState();
      syncState(fresh);
      setToast(`Output folder set to ${picked}`);
    }
  };

  const handleChooseSingleFolder = async () => {
    const picked = await bridge.chooseSingleFolder();
    if (picked) {
      const fresh = await bridge.getState();
      syncState(fresh);
      setToast(`Single video folder set to ${picked}`);
    }
  };

  const handleChooseBulkFolder = async () => {
    const picked = await bridge.chooseBulkFolder();
    if (picked) {
      const fresh = await bridge.getState();
      syncState(fresh);
      setToast(`Bulk reels folder set to ${picked}`);
    }
  };

  const handleDownloadBulk = async () => {
    if (!state || runLock || state.progress.running) return;
    if (!state.settings.bulkOutputFolder) {
      setBulkError('Choose a bulk reels folder first.');
      return;
    }
    const urls = bulkUrlsText
      .split(/[\r\n]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (urls.length === 0) {
      setBulkError('Paste at least one video or reel link.');
      return;
    }
    setRunLock(true);
    setBulkError('');
    setBulkResult(null);
    setToast('');
    try {
      const res = await bridge.downloadBulkReels(urls, state.settings.bulkOutputFolder);
      syncState(res.state);
      setBulkResult({ saved: res.saved, failed: res.failed });
      if (res.failed.length === 0 && res.saved > 0) {
        setToast(`All videos downloaded (${res.saved})`);
      } else {
        setToast(`Saved ${res.saved} of ${urls.length} videos.`);
      }
    } catch (ex) {
      setBulkError(ex instanceof Error ? ex.message : 'Bulk download failed.');
    } finally {
      setRunLock(false);
    }
  };

  const handleInspectSingle = async () => {
    if (!singleUrl.trim() || singleInspecting) return;
    setSingleInspecting(true);
    setSingleError('');
    setSingleInfo(null);
    setSingleSavedPath('');
    try {
      const info = await bridge.inspectSingleVideo(singleUrl.trim());
      setSingleInfo(info);
    } catch (ex) {
      setSingleError(ex instanceof Error ? ex.message : 'Could not load video quality options.');
    } finally {
      setSingleInspecting(false);
    }
  };

  const handleDownloadSingle = async (opt: VideoFormatOption) => {
    if (!state || !singleInfo || runLock || state.progress.running) return;
    if (!state.settings.singleOutputFolder) {
      setSingleError('Choose a single video output folder first.');
      return;
    }
    setRunLock(true);
    setSingleError('');
    setSingleSavedPath('');
    try {
      const res = await bridge.downloadSingleVideo({
        url: singleInfo.canonicalUrl,
        formatId: opt.formatId,
        hasAudio: opt.hasAudio,
        mediaId: singleInfo.mediaId,
        title: singleInfo.title,
        platform: singleInfo.platform,
        handle: singleInfo.handle,
        outputFolder: state.settings.singleOutputFolder,
      });
      syncState(res.state);
      setSingleSavedPath(res.filePath);
      setToast(`Saved ${singleInfo.title} (${opt.label})`);
    } catch (ex) {
      setSingleError(ex instanceof Error ? ex.message : 'Download failed.');
    } finally {
      setRunLock(false);
    }
  };

  const handleQtyChange = async (raw: string) => {
    const parsed = Math.max(1, Math.floor(Number(raw) || 1));
    const fresh = await bridge.setQty(parsed);
    syncState(fresh);
  };

  const handleAddMain = async (chosenTab?: 'videos' | 'shorts') => {
    const raw = chosenTab && needsMainTab ? `${needsMainTab.baseUrl}/${chosenTab}` : linkDraft;
    const parsed = parseProfileUrl(raw);
    if (!parsed.ok) {
      if (parsed.needsTabChoice) {
        setNeedsMainTab({ baseUrl: parsed.baseUrl, handle: parsed.handle });
        setToast('');
        return;
      }
      setToast(parsed.error);
      return;
    }
    const nickErr = validateNickname(nickDraft);
    if (nickErr) {
      setToast(nickErr);
      return;
    }
    try {
      const beforeIds = new Set(state?.groups.map((g) => g.id) ?? []);
      const fresh = await bridge.addMainProfile({
        canonicalUrl: parsed.canonicalUrl,
        platform: parsed.platform,
        tab: parsed.tab,
        handle: parsed.handle,
        nickname: nickDraft.trim(),
      });
      const added = fresh.groups.find((g) => !beforeIds.has(g.id));
      syncState(fresh, added?.id);
      setLinkDraft('');
      setNickDraft('');
      setShowAddNick(false);
      setNeedsMainTab(null);
      setToast(`Added ${nickDraft.trim() || '@' + parsed.handle}`);
    } catch (ex) {
      setToast(ex instanceof Error ? ex.message : 'Could not add profile.');
    }
  };

  const handleAddSub = async (groupId: number, chosenTab?: 'videos' | 'shorts') => {
    const raw = chosenTab && needsSubTab ? `${needsSubTab.baseUrl}/${chosenTab}` : subLinkDraft;
    const parsed = parseProfileUrl(raw);
    if (!parsed.ok) {
      if (parsed.needsTabChoice) {
        setNeedsSubTab({ baseUrl: parsed.baseUrl, handle: parsed.handle });
        setSubError('');
        setToast('');
        return;
      }
      setSubError(parsed.error);
      setToast(parsed.error);
      return;
    }
    const nickErr = validateNickname(subNickDraft);
    if (nickErr) {
      setSubError(nickErr);
      setToast(nickErr);
      return;
    }
    try {
      const fresh = await bridge.addSubProfile(groupId, {
        canonicalUrl: parsed.canonicalUrl,
        platform: parsed.platform,
        tab: parsed.tab,
        handle: parsed.handle,
        nickname: subNickDraft.trim(),
      });
      syncState(fresh);
      setSubFormGroupId(null);
      setSubLinkDraft('');
      setSubNickDraft('');
      setSubError('');
      setNeedsSubTab(null);
      setToast(`Added sub-profile @${parsed.handle}`);
    } catch (ex) {
      const msg = ex instanceof Error ? ex.message : 'Could not add sub-profile.';
      setSubError(msg);
      setToast(msg);
    }
  };

  const handleRunDownload = async () => {
    if (!state || runLock || state.progress.running) return;
    if (selected.size === 0) {
      setToast('Select at least one profile.');
      return;
    }
    let targetFolder = state.settings.outputFolder;
    if (!targetFolder) {
      const picked = await bridge.chooseFolder();
      if (!picked) {
        setToast('Choose an output folder first.');
        return;
      }
      targetFolder = picked;
    }
    setRunLock(true);
    setToast('');
    try {
      const orderedSelectedIds = state.groups.filter((g) => selected.has(g.id)).map((g) => g.id);
      const fresh = await bridge.startDownload(orderedSelectedIds, state.settings.qty, targetFolder);
      syncState(fresh);
      if (fresh.progress.message) setToast(fresh.progress.message);
    } catch (ex) {
      setToast(ex instanceof Error ? ex.message : 'Download failed.');
    } finally {
      setRunLock(false);
    }
  };

  const handleStop = async () => {
    await bridge.stopDownload();
    setToast('Stopping after current item...');
  };

  const closeMenu = useCallback((restoreFocus = false) => {
    setMenuTarget((prev) => {
      if (restoreFocus && prev?.anchorEl) {
        prev.anchorEl.focus({ preventScroll: true });
      }
      return null;
    });
  }, []);

  const renderEnableToggle = (src: SourceAccount) => {
    const isEnabled = src.enabled !== false;
    return (
      <button
        type="button"
        className="open-ext"
        disabled={isRunning}
        title={isEnabled ? 'Disable profile (pause downloads)' : 'Profile disabled — click to enable'}
        aria-label={isEnabled ? `Disable ${displayName(src)}` : `Enable ${displayName(src)}`}
        style={isEnabled ? undefined : { color: '#f56921', borderColor: 'rgba(245,105,33,0.5)' }}
        onClick={async () => {
          const fresh = await bridge.setSourceEnabled(src.id, !isEnabled);
          syncState(fresh);
          setToast(`${displayName(src)} ${!isEnabled ? 'enabled' : 'disabled'}.`);
        }}
      >
        <UiIcon name={isEnabled ? 'pause' : 'play'} size={13} />
      </button>
    );
  };

  const renderQtyStepper = (src: SourceAccount) => {
    const q = src.qty ?? 1;
    return (
      <div className="qty-stepper" title="Videos to download for this profile">
        <button
          type="button"
          title="Increase videos for this profile"
          aria-label={`Increase videos for ${displayName(src)}`}
          disabled={isRunning}
          onClick={async () => {
            const fresh = await bridge.setSourceQty(src.id, q + 1);
            syncState(fresh);
          }}
        >
          ▲
        </button>
        <span>{q}</span>
        <button
          type="button"
          title="Decrease videos for this profile"
          aria-label={`Decrease videos for ${displayName(src)}`}
          disabled={isRunning || q <= 1}
          onClick={async () => {
            const fresh = await bridge.setSourceQty(src.id, Math.max(1, q - 1));
            syncState(fresh);
          }}
        >
          ▼
        </button>
      </div>
    );
  };

  if (!state) {
    return (
      <div className="app-shell">
        <div className="top">
          <ReelUthaLogo />
          <HeroCenter />
          <div />
        </div>
        <div className="toast">Loading ReelUtha...</div>
      </div>
    );
  }

  const { settings, groups, errors, history, progress } = state;
  const isRunning = runLock || progress.running;

  return (
    <div className="app-shell">
      <header className="top">
        <ReelUthaLogo />
        <HeroCenter />
        <div className="top-right">
          <select
            className="quality-select"
            aria-label="Download quality"
            title="Download quality"
            disabled={isRunning}
            value={settings.downloadQuality || 'best'}
            onChange={async (e) => {
              const fresh = await bridge.setDownloadQuality(e.target.value);
              syncState(fresh);
            }}
          >
            <option value="best">Best (Default)</option>
            <option value="fast_mp4">Fast MP4 (Small)</option>
            <option value="1080p">1080p HD</option>
            <option value="720p">720p HD</option>
            <option value="480p">480p SD</option>
            <option value="360p">360p (Data Saver)</option>
          </select>
          <button
            type="button"
            className="btn folder-btn"
            onClick={() => void handleChooseFolder()}
            title={settings.outputFolder || 'Choose output folder'}
          >
            <UiIcon name="folder" />
            <div className="folder-text">
              <small>Output folder</small>
              <b>{settings.outputFolder || 'Choose folder'}</b>
            </div>
            <UiIcon name="chevron-down" />
          </button>
        </div>
      </header>

      <div
        className={`toast ${toast.startsWith('All videos downloaded') || toast.startsWith('Saved') ? 'success' : ''}`}
        role="status"
      >
        {toast}
      </div>

      {isRunning && (
        <div className="progress-banner" role="status">
          <div className="progress-main">
            <div>
              <strong>Downloading</strong>{' '}
              {progress.currentGroup ? `· ${progress.currentGroup}` : ''}
              {progress.currentItem ? ` — ${progress.currentItem}` : ''}
              {progress.total > 0 ? ` (${progress.completed}/${progress.total})` : ''}
              {typeof progress.percent === 'number' ? ` · ${progress.percent}%` : ''}
              {progress.speed ? ` (${progress.speed})` : ''}
            </div>
            <div className="progress-track">
              <div
                className="progress-fill"
                style={{ width: `${Math.max(2, Math.min(100, progress.percent ?? 0))}%` }}
              />
            </div>
          </div>
          <button type="button" className="btn stop" onClick={() => void handleStop()}>
            <UiIcon name="stop" size={14} /> Stop
          </button>
        </div>
      )}

      {tab === 'Profiles' && (
        <>
          <div className="controls">
            <label className="count-wrap">
              Videos per profile
              <input
                type="number"
                min={1}
                step={1}
                value={settings.qty}
                onChange={(e) => void handleQtyChange(e.target.value)}
                disabled={isRunning}
              />
            </label>
            <span className="helper-inline">Includes sub-profiles.</span>
            <button
              type="button"
              className="btn go"
              disabled={isRunning || selected.size === 0}
              onClick={() => void handleRunDownload()}
            >
              Download Latest Videos
            </button>
          </div>

          <form
            className="linkbar"
            onSubmit={(e) => {
              e.preventDefault();
              void handleAddMain();
            }}
          >
            <input
              placeholder="Paste main profile link"
              aria-label="Main profile link"
              value={linkDraft}
              onChange={(e) => {
                setLinkDraft(e.target.value);
                setNeedsMainTab(null);
              }}
            />
            {showAddNick && (
              <input
                style={{ maxWidth: 180 }}
                placeholder="Nickname (optional)"
                aria-label="Nickname"
                value={nickDraft}
                onChange={(e) => setNickDraft(e.target.value)}
              />
            )}
            <button
              type="button"
              className="btn lite"
              onClick={() => setShowAddNick((v) => !v)}
            >
              {showAddNick ? 'Hide nickname' : 'Nickname'}
            </button>
            <button type="submit" className="btn add-pill">
              + Add profile
            </button>
          </form>

          {needsMainTab && (
            <div className="modal-inline">
              <div className="tab-choice">
                <span>
                  Choose a tab for <b>@{needsMainTab.handle}</b>:
                </span>
                <button type="button" className="btn" onClick={() => void handleAddMain('videos')}>
                  Videos
                </button>
                <button type="button" className="btn" onClick={() => void handleAddMain('shorts')}>
                  Shorts
                </button>
                <button
                  type="button"
                  className="btn lite"
                  onClick={() => setNeedsMainTab(null)}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </>
      )}

      <div className="actions">
        <div className="line" role="tablist" aria-label="Views">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'Profiles'}
            className={`btn ${tab === 'Profiles' ? 'active' : 'lite'}`}
            onClick={() => setTab('Profiles')}
          >
            Profiles
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'Groups'}
            className={`btn ${tab === 'Groups' ? 'active' : 'lite'}`}
            onClick={() => setTab('Groups')}
          >
            Groups
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'Single'}
            className={`btn ${tab === 'Single' ? 'active' : 'lite'}`}
            onClick={() => setTab('Single')}
          >
            Single Video
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'Bulk'}
            className={`btn ${tab === 'Bulk' ? 'active' : 'lite'}`}
            onClick={() => setTab('Bulk')}
          >
            Bulk Download Reels
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'Errors'}
            className={`btn ${tab === 'Errors' ? 'active' : 'lite'}`}
            onClick={() => setTab('Errors')}
          >
            Errors ({errors.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'History'}
            className={`btn ${tab === 'History' ? 'active' : 'lite'}`}
            onClick={() => setTab('History')}
          >
            History
          </button>
        </div>
      </div>

      {tab === 'Profiles' && (
        <>
          {groups.length === 0 ? (
            <div className="empty-state">
              <h3>No profiles saved yet</h3>
              <p>Paste a YouTube, Instagram, or TikTok profile link above to add your first profile.</p>
            </div>
          ) : (
            <>
              <div className="selection">
                <button
                  type="button"
                  className="btn lite"
                  onClick={() => setSelected(new Set(groups.map((g) => g.id)))}
                >
                  Select all
                </button>
                <button
                  type="button"
                  className="btn lite"
                  onClick={() => setSelected(new Set())}
                >
                  Deselect all
                </button>
                <strong>
                  {selected.size} of {groups.length} selected
                </strong>
              </div>

              <div>
                {groups.map((g) => {
                  const main = g.sources[0];
                  const subs = g.sources.slice(1);
                  const isExp = expanded.has(g.id);
                  const isChecked = selected.has(g.id);

                  return (
                    <div className="group" key={g.id} style={main.enabled === false ? { opacity: 0.58 } : undefined}>
                      <div className="account">
                        <input
                          type="checkbox"
                          aria-label={`Select ${displayName(main)}`}
                          checked={isChecked}
                          onChange={(e) => {
                            setSelected((prev) => {
                              const next = new Set(prev);
                              if (e.target.checked) next.add(g.id);
                              else next.delete(g.id);
                              return next;
                            });
                          }}
                        />
                        <div className="person">
                          <PlatformBadge platform={main.platform} />
                          <div>
                            <b>
                              {displayName(main)}
                              {g.mode === 'all_sources' && <span className="mode-tag">All sources</span>}
                            </b>
                            <small>
                              {main.nickname ? `@${main.handle} · ` : ''}
                              {main.platform === 'youtube'
                                ? 'YouTube'
                                : main.platform === 'instagram'
                                  ? 'Instagram'
                                  : 'TikTok'}{' '}
                              · {main.tab} ·{' '}
                              {main.customGroupNames && main.customGroupNames.length > 0
                                ? main.customGroupNames.join(', ')
                                : 'No Groups'}
                            </small>
                          </div>
                        </div>
                        {g.mode === 'all_sources' && subs.length > 0 && (
                          <button
                            type="button"
                            className="btn"
                            style={{ fontSize: 12, padding: '4px 9px' }}
                            onClick={async () => {
                              const fresh = await bridge.splitGroup(g.id);
                              syncState(fresh);
                              setToast('Split into separate profiles.');
                            }}
                          >
                            Split into separate profiles
                          </button>
                        )}

                        {main.lastTitle && <div className="caption">{main.lastTitle}</div>}
                        <span
                          className={`state ${
                            main.enabled === false
                              ? ''
                              : (isRunning && progress.groupId === g.id) ||
                                main.lastStatus?.includes('New') ||
                                main.lastStatus?.includes('Latest') ||
                                main.lastStatus?.includes('Older') ||
                                main.lastStatus?.includes('Recent')
                                ? 'fresh'
                                : ''
                          }`}
                        >
                          {main.enabled === false
                            ? 'Disabled'
                            : isRunning && progress.groupId === g.id
                              ? `Downloading ${progress.percent ?? 0}%`
                              : main.lastStatus || 'Ready'}
                        </span>

                        <button
                          type="button"
                          className="btn lite"
                          onClick={() => {
                            setExpanded((prev) => {
                              const next = new Set(prev);
                              if (next.has(g.id)) next.delete(g.id);
                              else next.add(g.id);
                              return next;
                            });
                          }}
                        >
                          {subs.length} subs <UiIcon name={isExp ? 'chevron-up' : 'chevron-down'} />
                        </button>

                        {g.mode === 'all_sources' && renderQtyStepper(main)}

                        {renderEnableToggle(main)}

                        <button
                          type="button"
                          className="open-ext"
                          title="Open in browser"
                          aria-label={`Open ${displayName(main)} in browser`}
                          onClick={() => void bridge.openExternal(main.canonicalUrl)}
                        >
                          <UiIcon name="external-link" size={14} />
                        </button>

                        <button
                          type="button"
                          className="btn lite"
                          aria-label={`Manage ${displayName(main)}`}
                          aria-expanded={menuTarget?.source.id === main.id}
                          onClick={(e) => {
                            const btn = e.currentTarget;
                            if (menuTarget?.source.id === main.id) {
                              closeMenu(true);
                            } else {
                              setMenuTarget({ anchorEl: btn, group: g, source: main, sourceIndex: 0 });
                            }
                          }}
                        >
                          <UiIcon name="ellipsis" />
                        </button>
                      </div>

                      {g.lastSummary && <div className="summary-tag">{g.lastSummary}</div>}

                      {!isExp && g.contributingSubs && g.contributingSubs.length > 0 && (
                        <div className="from-sub">
                          From {g.contributingSubs.map((h) => `@${h}`).join(', ')}
                        </div>
                      )}

                      {!isExp && g.error && <div className="error-text">{g.error.reason}</div>}

                      {isExp && (
                        <div className="children">
                          {g.mode === 'all_sources' && (
                            <>
                              <div className="account">
                                <input
                                  type="checkbox"
                                  aria-label={`Include ${displayName(main)} in group download`}
                                  checked={main.enabled !== false}
                                  onChange={async (e) => {
                                    const fresh = await bridge.setSourceEnabled(main.id, e.target.checked);
                                    syncState(fresh);
                                  }}
                                />
                                <small>Include main ({displayName(main)}) in group download</small>
                              </div>
                              <div className="account">
                                <input
                                  type="checkbox"
                                  aria-label={`Fallback remaining slots to ${displayName(main)}`}
                                  checked={Boolean(g.fallbackToFirst)}
                                  onChange={async (e) => {
                                    const fresh = await bridge.setGroupFallback(g.id, e.target.checked);
                                    syncState(fresh);
                                  }}
                                />
                                <small>If others have no new videos, fill remaining slots from first profile</small>
                              </div>
                            </>
                          )}
                          {subs.map((sub, idx) => {
                            const isHit =
                              sub.lastStatus?.includes('New') ||
                              sub.lastStatus?.includes('Latest') ||
                              sub.lastStatus?.includes('Older') ||
                              sub.lastStatus?.includes('Recent');
                            return (
                              <div className={`account ${isHit ? 'hit' : ''}`} key={sub.id}>
                                {g.mode === 'all_sources' && (
                                  <input
                                    type="checkbox"
                                    aria-label={`Include ${displayName(sub)} in group download`}
                                    checked={sub.enabled !== false}
                                    onChange={async (e) => {
                                      const fresh = await bridge.setSourceEnabled(sub.id, e.target.checked);
                                      syncState(fresh);
                                    }}
                                  />
                                )}
                                <span className="rank">{idx + 1}</span>
                                <div className="person">
                                  <PlatformBadge platform={sub.platform} />
                                  <div>
                                    <b>{displayName(sub)}</b>
                                    <small>
                                      {sub.nickname ? `@${sub.handle} · ` : ''}
                                      {sub.platform === 'youtube'
                                        ? 'YouTube'
                                        : sub.platform === 'instagram'
                                          ? 'Instagram'
                                          : 'TikTok'}{' '}
                                      · {sub.tab} ·{' '}
                                      {sub.customGroupNames && sub.customGroupNames.length > 0
                                        ? sub.customGroupNames.join(', ')
                                        : 'No Groups'}
                                    </small>
                                  </div>
                                </div>
                                {sub.lastTitle && <div className="caption">{sub.lastTitle}</div>}
                                <span className={`state ${isHit ? 'fresh' : ''}`}>
                                  {sub.lastStatus || 'Ready'}
                                </span>
                                {g.mode === 'all_sources' && renderQtyStepper(sub)}
                                <button
                                  type="button"
                                  className="open-ext"
                                  title="Open in browser"
                                  aria-label={`Open ${displayName(sub)} in browser`}
                                  onClick={() => void bridge.openExternal(sub.canonicalUrl)}
                                >
                                  <UiIcon name="external-link" size={14} />
                                </button>
                                <button
                                  type="button"
                                  className="btn lite"
                                  aria-label={`Manage ${displayName(sub)}`}
                                  aria-expanded={menuTarget?.source.id === sub.id}
                                  onClick={(e) => {
                                    const btn = e.currentTarget;
                                    if (menuTarget?.source.id === sub.id) {
                                      closeMenu(true);
                                    } else {
                                      setMenuTarget({
                                        anchorEl: btn,
                                        group: g,
                                        source: sub,
                                        sourceIndex: idx + 1,
                                      });
                                    }
                                  }}
                                >
                                  <UiIcon name="ellipsis" />
                                </button>
                              </div>
                            );
                          })}

                          {subFormGroupId === g.id ? (
                            <form
                              className="modal-inline"
                              onSubmit={(e) => {
                                e.preventDefault();
                                void handleAddSub(g.id);
                              }}
                            >
                              <h3>Add sub-profile under {displayName(main)}</h3>
                              <label>
                                Profile link
                                <input
                                  placeholder="https://instagram.com/username/reels"
                                  value={subLinkDraft}
                                  onChange={(e) => {
                                    setSubLinkDraft(e.target.value);
                                    setNeedsSubTab(null);
                                  }}
                                />
                              </label>
                              {needsSubTab && (
                                <div className="tab-choice">
                                  <small>Choose a tab for @{needsSubTab.handle}:</small>
                                  <button
                                    type="button"
                                    className="btn"
                                    onClick={() => void handleAddSub(g.id, 'videos')}
                                  >
                                    Videos
                                  </button>
                                  <button
                                    type="button"
                                    className="btn"
                                    onClick={() => void handleAddSub(g.id, 'shorts')}
                                  >
                                    Shorts
                                  </button>
                                </div>
                              )}
                              <label>
                                Nickname (optional)
                                <input
                                  placeholder="Use social username"
                                  value={subNickDraft}
                                  onChange={(e) => setSubNickDraft(e.target.value)}
                                />
                              </label>
                              {subError && <div className="error-text" role="alert">{subError}</div>}
                              <div className="line">
                                <button type="submit" className="btn go">
                                  Save sub-profile
                                </button>
                                <button
                                  type="button"
                                  className="btn lite"
                                  onClick={() => {
                                    setSubFormGroupId(null);
                                    setSubError('');
                                    setNeedsSubTab(null);
                                  }}
                                >
                                  Cancel
                                </button>
                              </div>
                            </form>
                          ) : (
                            <button
                              type="button"
                              className="btn plus"
                              onClick={() => {
                                setSubFormGroupId(g.id);
                                setSubLinkDraft('');
                                setSubNickDraft('');
                                setSubError('');
                                setNeedsSubTab(null);
                              }}
                            >
                              + Add sub-profile
                            </button>
                          )}

                          {g.error && <div className="error-text">{g.error.reason}</div>}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              <div className="rule">
                New on main → Sub-profiles in order → Latest unsaved older videos
              </div>
            </>
          )}
        </>
      )}

      {tab === 'Groups' && (() => {
        const openedGroup = openCustomGroupId !== null
          ? (state.customGroups ?? []).find((cg) => cg.id === openCustomGroupId) ?? null
          : null;

        if (openedGroup) {
          return (
            <div className="panel-card">
              <div className="actions" style={{ marginTop: 0 }}>
                <div className="line">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => setOpenCustomGroupId(null)}
                  >
                    <UiIcon name="arrow-left" size={16} /> Back
                  </button>
                  <div>
                    <h2 style={{ margin: 0 }}>{openedGroup.name}</h2>
                    <small>
                      Folder: {settings.outputFolder ? `${settings.outputFolder}/${openedGroup.name}` : 'Choose Output folder (top right)'}
                    </small>
                  </div>
                </div>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setEditingCustomGroupId(editingCustomGroupId === openedGroup.id ? null : openedGroup.id)}
                >
                  {editingCustomGroupId === openedGroup.id ? 'Done' : '+ Add / Edit profiles'}
                </button>
              </div>

              <label style={{ display: 'flex', alignItems: 'center', gap: 10, margin: '10px 0', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={Boolean(openedGroup.fallbackToFirst)}
                  onChange={async (e) => {
                    const fresh = await bridge.setCustomGroupFallback(openedGroup.id, e.target.checked);
                    syncState(fresh);
                  }}
                />
                <small>If others have no new videos, fill remaining slots from first profile</small>
              </label>

              {(openedGroup.profileGroups ?? []).length === 0 ? (
                <div className="empty-state">
                  <h3>No profiles in this group yet</h3>
                  <p>Click + Add / Edit profiles above to add saved profiles.</p>
                </div>
              ) : (
                <div>
                  {(openedGroup.profileGroups ?? []).map((pg) => {
                    const pgMain = pg.sources[0];
                    const pgSubs = pg.sources.slice(1);
                    return (
                      <div className="group" key={pg.id} style={pgMain.enabled === false ? { opacity: 0.58 } : undefined}>
                        <div className="account">
                          <div className="person">
                            <PlatformBadge platform={pgMain.platform} />
                            <div>
                              <b>{displayName(pgMain)}</b>
                              <small>
                                {pgMain.nickname ? `@${pgMain.handle} · ` : ''}
                                {pgMain.platform === 'youtube'
                                  ? 'YouTube'
                                  : pgMain.platform === 'instagram'
                                    ? 'Instagram'
                                    : 'TikTok'}{' '}
                                · {pgMain.tab}
                                {pgSubs.length > 0 ? ` · ${pgSubs.length} sub${pgSubs.length === 1 ? '' : 's'}` : ''}
                              </small>
                            </div>
                          </div>
                          {pgMain.enabled === false ? (
                            <span className="state">Disabled</span>
                          ) : (
                            pgMain.lastStatus && <span className="state fresh">{pgMain.lastStatus}</span>
                          )}
                          {renderQtyStepper(pgMain)}
                          {renderEnableToggle(pgMain)}
                          <button
                            type="button"
                            className="open-ext"
                            title="Open in browser"
                            aria-label={`Open ${displayName(pgMain)} in browser`}
                            onClick={() => void bridge.openExternal(pgMain.canonicalUrl)}
                          >
                            <UiIcon name="external-link" size={14} />
                          </button>
                        </div>
                        {pgSubs.length > 0 && (
                          <div className="children">
                            {pgSubs.map((sub, idx) => (
                              <div className="account" key={sub.id}>
                                <span className="rank">{idx + 1}</span>
                                <div className="person">
                                  <PlatformBadge platform={sub.platform} />
                                  <div>
                                    <b>{displayName(sub)}</b>
                                    <small>
                                      @{sub.handle} · {sub.tab}
                                    </small>
                                  </div>
                                </div>
                                {sub.lastStatus && <span className="state fresh">{sub.lastStatus}</span>}
                                <button
                                  type="button"
                                  className="open-ext"
                                  title="Open in browser"
                                  aria-label={`Open ${displayName(sub)} in browser`}
                                  onClick={() => void bridge.openExternal(sub.canonicalUrl)}
                                >
                                  <UiIcon name="external-link" size={14} />
                                </button>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {editingCustomGroupId === openedGroup.id && (
                <div className="modal-inline">
                  <h3>Select saved profiles for {openedGroup.name}</h3>
                  {groups.length === 0 ? (
                    <small>No saved profiles yet. Add profiles in the Profiles tab first.</small>
                  ) : (
                    groups.map((pg) => {
                      const pgMain = pg.sources[0];
                      const pgSubsCount = pg.sources.length - 1;
                      const memberGroupIds = new Set((openedGroup.profileGroups ?? []).map((m) => m.id));
                      return (
                        <label
                          key={pg.id}
                          style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: 'pointer' }}
                        >
                          <input
                            type="checkbox"
                            checked={memberGroupIds.has(pg.id)}
                            onChange={async (e) => {
                              const nextIds = new Set(memberGroupIds);
                              if (e.target.checked) nextIds.add(pg.id);
                              else nextIds.delete(pg.id);
                              const fresh = await bridge.setCustomGroupProfiles(openedGroup.id, [...nextIds]);
                              syncState(fresh);
                            }}
                          />
                          <span>
                            {displayName(pgMain)} (@{pgMain.handle} · {pgMain.tab}
                            {pgSubsCount > 0 ? ` · ${pgSubsCount} sub${pgSubsCount === 1 ? '' : 's'}` : ''})
                          </span>
                        </label>
                      );
                    })
                  )}
                </div>
              )}
            </div>
          );
        }

        return (
          <div className="panel-card">
            <div className="controls" style={{ marginTop: 0 }}>
              <label className="count-wrap">
                Videos per profile
                <input
                  type="number"
                  min={1}
                  step={1}
                  value={settings.qty}
                  onChange={(e) => void handleQtyChange(e.target.value)}
                  disabled={isRunning}
                />
              </label>
              <button
                type="button"
                className="btn go"
                disabled={isRunning || selectedCustomGroups.size === 0}
                onClick={async () => {
                  if (!state || runLock || isRunning) return;
                  let targetFolder = settings.outputFolder;
                  if (!targetFolder) {
                    const picked = await bridge.chooseFolder();
                    if (!picked) {
                      setToast('Choose an Output folder first.');
                      return;
                    }
                    targetFolder = picked;
                  }
                  setRunLock(true);
                  setToast('');
                  try {
                    const ids = state.customGroups.filter((cg) => selectedCustomGroups.has(cg.id)).map((cg) => cg.id);
                    const fresh = await bridge.startCustomGroupDownload(ids, settings.qty, targetFolder);
                    syncState(fresh);
                    if (fresh.progress.message) setToast(fresh.progress.message);
                  } catch (ex) {
                    setToast(ex instanceof Error ? ex.message : 'Group download failed.');
                  } finally {
                    setRunLock(false);
                  }
                }}
              >
                Download Group Videos
              </button>
            </div>

            <form
              className="linkbar"
              onSubmit={async (e) => {
                e.preventDefault();
                if (!customGroupNameDraft.trim()) {
                  setToast('Enter a group name.');
                  return;
                }
                const res = await bridge.createCustomGroup(customGroupNameDraft.trim());
                syncState(res.state);
                setSelectedCustomGroups((prev) => new Set(prev).add(res.customGroupId));
                setEditingCustomGroupId(res.customGroupId);
                setOpenCustomGroupId(res.customGroupId);
                setCustomGroupNameDraft('');
                setToast('Group created. Select profiles to add.');
              }}
            >
              <input
                placeholder="Enter group name (e.g. Daily Reels)"
                aria-label="Group name"
                value={customGroupNameDraft}
                onChange={(e) => setCustomGroupNameDraft(e.target.value)}
              />
              <button type="submit" className="btn add-pill">
                + Create group
              </button>
            </form>

            {(state.customGroups ?? []).length === 0 ? (
              <div className="empty-state">
                <h3>No groups created yet</h3>
                <p>Create a named group above and add your saved profiles to it.</p>
              </div>
            ) : (
              <>
                <div className="selection">
                  <button
                    type="button"
                    className="btn lite"
                    onClick={() => setSelectedCustomGroups(new Set(state.customGroups.map((cg) => cg.id)))}
                  >
                    Select all
                  </button>
                  <button
                    type="button"
                    className="btn lite"
                    onClick={() => setSelectedCustomGroups(new Set())}
                  >
                    Deselect all
                  </button>
                  <small>Double-click a group to view its profiles</small>
                  <strong>
                    {selectedCustomGroups.size} of {state.customGroups.length} selected
                  </strong>
                </div>

                {state.customGroups.map((cg) => (
                  <div
                    className="group"
                    key={cg.id}
                    onDoubleClick={() => setOpenCustomGroupId(cg.id)}
                    style={{ cursor: 'pointer' }}
                    title="Double-click to open group profiles"
                  >
                    <div className="account">
                      <input
                        type="checkbox"
                        aria-label={`Select group ${cg.name}`}
                        checked={selectedCustomGroups.has(cg.id)}
                        onClick={(e) => e.stopPropagation()}
                        onChange={(e) => {
                          setSelectedCustomGroups((prev) => {
                            const next = new Set(prev);
                            if (e.target.checked) next.add(cg.id);
                            else next.delete(cg.id);
                            return next;
                          });
                        }}
                      />
                      <div className="person">
                        <div>
                          <b>{cg.name}</b>
                          <small>
                            {cg.sources.length} profile{cg.sources.length === 1 ? '' : 's'} ·{' '}
                            {settings.outputFolder ? `${settings.outputFolder}/${cg.name}` : 'No output folder set'}
                          </small>
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn"
                        onClick={(e) => {
                          e.stopPropagation();
                          setOpenCustomGroupId(cg.id);
                          setEditingCustomGroupId(cg.id);
                        }}
                      >
                        + Add / Edit profiles
                      </button>
                      <button
                        type="button"
                        className="btn lite"
                        style={{ color: '#ff9c80' }}
                        onClick={async (e) => {
                          e.stopPropagation();
                          const fresh = await bridge.deleteCustomGroup(cg.id);
                          syncState(fresh);
                        }}
                      >
                        Delete
                      </button>
                    </div>
                    {cg.lastSummary && <div className="summary-tag">{cg.lastSummary}</div>}
                  </div>
                ))}
              </>
            )}
          </div>
        );
      })()}

      {tab === 'Single' && (
        <div className="panel-card">
          <div className="actions" style={{ marginTop: 0 }}>
            <h2 style={{ margin: 0 }}>Single video download</h2>
            <button
              type="button"
              className="btn folder-btn"
              style={{ maxWidth: 340 }}
              onClick={() => void handleChooseSingleFolder()}
              title={settings.singleOutputFolder || 'Choose single video folder'}
            >
              <UiIcon name="folder" />
              <div className="folder-text">
                <small>Single video folder</small>
                <b>{settings.singleOutputFolder || 'Choose folder'}</b>
              </div>
              <UiIcon name="chevron-down" />
            </button>
          </div>

          <form
            className="linkbar"
            onSubmit={(e) => {
              e.preventDefault();
              void handleInspectSingle();
            }}
          >
            <input
              placeholder="Paste video or reel link"
              aria-label="Single video link"
              value={singleUrl}
              onChange={(e) => setSingleUrl(e.target.value)}
            />
            <button type="submit" className="btn add-pill" disabled={singleInspecting || isRunning}>
              {singleInspecting ? 'Checking...' : 'Check quality'}
            </button>
          </form>

          {singleError && <div className="error-text" role="alert">{singleError}</div>}

          {singleSavedPath && (
            <div className="progress-banner" style={{ marginTop: 10 }}>
              <div>
                <strong>Saved:</strong> {singleSavedPath}
              </div>
              <button type="button" className="btn" onClick={() => void bridge.openFolder(singleSavedPath)}>
                Open folder
              </button>
            </div>
          )}

          {singleInfo && (
            <div style={{ marginTop: 12 }}>
              <div className="person" style={{ marginBottom: 10 }}>
                <PlatformBadge platform={singleInfo.platform} />
                <div>
                  <b>{singleInfo.title}</b>
                  <small>
                    @{singleInfo.handle}
                    {singleInfo.duration > 0 ? ` · ${Math.floor(singleInfo.duration / 60)}m ${singleInfo.duration % 60}s` : ''}
                  </small>
                </div>
              </div>

              {singleInfo.options.map((opt) => (
                <div className="file-row" key={opt.formatId}>
                  <div>
                    <b>{opt.label}</b>
                    <small>
                      {opt.ext.toUpperCase()} · {opt.sizeText}
                    </small>
                  </div>
                  <button
                    type="button"
                    className="btn go"
                    style={{ padding: '8px 16px', fontSize: 13 }}
                    disabled={isRunning || !settings.singleOutputFolder}
                    onClick={() => void handleDownloadSingle(opt)}
                  >
                    Download
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === 'Bulk' && (
        <div className="panel-card">
          <div className="actions" style={{ marginTop: 0 }}>
            <div>
              <h2 style={{ margin: 0 }}>Bulk download reels</h2>
              <small>
                Uses top quality · {settings.cookiesFile ? 'YT Cookies: Loaded' : 'YT Cookies: None'} ·{' '}
                {settings.tiktokCookiesFile ? 'TT Cookies: Loaded' : 'TT Cookies: None'}
              </small>
            </div>
            <button
              type="button"
              className="btn folder-btn"
              style={{ maxWidth: 340 }}
              onClick={() => void handleChooseBulkFolder()}
              title={settings.bulkOutputFolder || 'Choose bulk reels folder'}
            >
              <UiIcon name="folder" />
              <div className="folder-text">
                <small>Bulk reels folder</small>
                <b>{settings.bulkOutputFolder || 'Choose folder'}</b>
              </div>
              <UiIcon name="chevron-down" />
            </button>
          </div>

          <div style={{ marginTop: 14 }}>
            <textarea
              rows={6}
              placeholder="Paste multiple video or reel links here (one link per line)"
              aria-label="Bulk reel links"
              value={bulkUrlsText}
              onChange={(e) => setBulkUrlsText(e.target.value)}
              style={{
                width: '100%',
                boxSizing: 'border-box',
                padding: '12px 14px',
                borderRadius: 12,
                border: '1px solid rgba(255,255,255,0.14)',
                background: 'rgba(0,0,0,0.22)',
                color: 'inherit',
                fontFamily: 'inherit',
                fontSize: 13,
                resize: 'vertical',
              }}
            />
          </div>

          <div className="actions" style={{ marginTop: 12 }}>
            <small>
              {(() => {
                const count = bulkUrlsText
                  .split(/[\r\n]+/)
                  .map((s) => s.trim())
                  .filter(Boolean).length;
                return `${count} link${count === 1 ? '' : 's'} ready`;
              })()}
            </small>
            <div className="line">
              {bulkUrlsText.trim() && (
                <button
                  type="button"
                  className="btn lite"
                  disabled={isRunning}
                  onClick={() => {
                    setBulkUrlsText('');
                    setBulkError('');
                    setBulkResult(null);
                  }}
                >
                  Clear
                </button>
              )}
              <button
                type="button"
                className="btn go"
                disabled={isRunning || !settings.bulkOutputFolder || !bulkUrlsText.trim()}
                onClick={() => void handleDownloadBulk()}
              >
                Download Reels
              </button>
            </div>
          </div>

          {bulkError && <div className="error-text" role="alert" style={{ marginTop: 10 }}>{bulkError}</div>}

          {bulkResult && (
            <div style={{ marginTop: 12 }}>
              <div className="summary-tag">
                Saved {bulkResult.saved} video{bulkResult.saved === 1 ? '' : 's'}
                {bulkResult.failed.length > 0 ? ` · ${bulkResult.failed.length} failed` : ''}
              </div>
              {bulkResult.failed.map((f, i) => (
                <div className="group" key={`${f.url}-${i}`} style={{ marginTop: 8 }}>
                  <div className="account">
                    <div className="person">
                      <small>{f.url}</small>
                    </div>
                  </div>
                  <div className="error-text">{f.reason}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === 'Errors' && (
        <div className="panel-card">
          <div className="actions" style={{ marginTop: 0, flexWrap: 'wrap', gap: 8 }}>
            <div>
              <h2 style={{ margin: 0 }}>Profiles to update</h2>
            </div>
            <div className="line" style={{ flexWrap: 'wrap', gap: 6 }}>
              <select
                className="quality-select"
                aria-label="Browser cookies"
                title="Use signed-in browser cookies"
                value={settings.cookiesBrowser || ''}
                onChange={async (e) => {
                  const fresh = await bridge.setCookiesBrowser(e.target.value);
                  syncState(fresh);
                  setToast(
                    e.target.value
                      ? `Using ${e.target.value} browser cookies.`
                      : 'Browser cookies disabled.'
                  );
                }}
              >
                <option value="">Browser: None</option>
                <option value="chrome">Chrome Cookies</option>
                <option value="edge">Edge Cookies</option>
                <option value="firefox">Firefox Cookies</option>
              </select>
              <button
                type="button"
                className="btn"
                title="Load exported YouTube cookies.txt"
                onClick={async () => {
                  const picked = await bridge.chooseCookiesFile();
                  if (picked) {
                    const fresh = await bridge.getState();
                    syncState(fresh);
                    setToast(`YouTube cookies loaded: ${picked}`);
                  }
                }}
              >
                {settings.cookiesFile ? 'YT Cookies: Loaded' : 'Load YT cookies.txt'}
              </button>
              {settings.cookiesFile && (
                <button
                  type="button"
                  className="btn lite"
                  onClick={async () => {
                    const fresh = await bridge.clearCookiesFile();
                    syncState(fresh);
                    setToast('YouTube cookies cleared.');
                  }}
                >
                  Clear
                </button>
              )}
              <button
                type="button"
                className="btn"
                title="Load exported TikTok cookies.txt"
                onClick={async () => {
                  const picked = await bridge.chooseTiktokCookiesFile();
                  if (picked) {
                    const fresh = await bridge.getState();
                    syncState(fresh);
                    setToast(`TikTok cookies loaded: ${picked}`);
                  }
                }}
              >
                {settings.tiktokCookiesFile ? 'TT Cookies: Loaded' : 'Load TikTok cookies.txt'}
              </button>
              {settings.tiktokCookiesFile && (
                <button
                  type="button"
                  className="btn lite"
                  onClick={async () => {
                    const fresh = await bridge.clearTiktokCookiesFile();
                    syncState(fresh);
                    setToast('TikTok cookies cleared.');
                  }}
                >
                  Clear
                </button>
              )}
              {errors.length > 0 && (
                <>
                  <button
                    type="button"
                    className="btn lite"
                    onClick={() => {
                      const allIds = new Set(errors.map((e) => e.groupId));
                      const allSelected = allIds.size > 0 && Array.from(allIds).every((id) => selectedErrorGroupIds.has(id));
                      setSelectedErrorGroupIds(allSelected ? new Set() : allIds);
                    }}
                  >
                    {errors.every((e) => selectedErrorGroupIds.has(e.groupId)) ? 'Unselect All' : 'Select All'}
                  </button>
                  <button
                    type="button"
                    className="btn go"
                    disabled={isRunning || !settings.outputFolder || selectedErrorGroupIds.size === 0}
                    onClick={async () => {
                      const ids = Array.from(selectedErrorGroupIds);
                      if (ids.length === 0) return;
                      setRunLock(true);
                      try {
                        const fresh = await bridge.retryGroups(ids, settings.qty, settings.outputFolder);
                        syncState(fresh);
                        const remainingIds = new Set(fresh.errors.map((e) => e.groupId));
                        setSelectedErrorGroupIds(new Set(ids.filter((id) => remainingIds.has(id))));
                      } finally {
                        setRunLock(false);
                      }
                    }}
                  >
                    Retry Selected ({selectedErrorGroupIds.size})
                  </button>
                  <button
                    type="button"
                    className="btn lite"
                    onClick={async () => {
                      const fresh = await bridge.clearAllErrors();
                      syncState(fresh);
                      setSelectedErrorGroupIds(new Set());
                      setToast('Errors cleared.');
                    }}
                  >
                    Clear Errors
                  </button>
                </>
              )}
            </div>
          </div>
          {errors.length === 0 ? (
            <div className="rule">No errors.</div>
          ) : (
            (() => {
              const runs: { key: string; label: string; items: typeof errors }[] = [];
              const byKey = new Map<string, { key: string; label: string; items: typeof errors }>();
              for (const err of errors) {
                const key = err.runId || err.runAt || err.occurredAt || 'Previous run';
                const label = err.runAt || err.occurredAt || 'Previous run';
                let bucket = byKey.get(key);
                if (!bucket) {
                  bucket = { key, label, items: [] };
                  byKey.set(key, bucket);
                  runs.push(bucket);
                }
                bucket.items.push(err);
              }
              return runs.map((run) => (
                <div key={run.key} style={{ marginTop: 12 }}>
                  <div style={{ marginBottom: 6 }}>
                    <small>Errors from run at: {run.label}</small>
                  </div>
                  {run.items.map((err) => (
                    <div className="group" key={`${run.key}-${err.id ?? err.groupId}-${err.sourceHandle}`}>
                <div className="account">
                  <div className="person" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <input
                      type="checkbox"
                      aria-label={`Select ${err.groupName}`}
                      checked={selectedErrorGroupIds.has(err.groupId)}
                      disabled={isRunning}
                      onChange={(e) => {
                        setSelectedErrorGroupIds((prev) => {
                          const next = new Set(prev);
                          if (e.target.checked) next.add(err.groupId);
                          else next.delete(err.groupId);
                          return next;
                        });
                      }}
                    />
                    <div>
                      <b>{err.groupName}</b>
                      <small>
                        @{err.sourceHandle} · {err.sourceTab}
                        {err.occurredAt ? ` · ${err.occurredAt}` : ''}
                      </small>
                    </div>
                  </div>
                  <div className="line">
                    <button
                      type="button"
                      className="btn"
                      disabled={isRunning || !settings.outputFolder}
                      onClick={async () => {
                        setRunLock(true);
                        try {
                          const fresh = await bridge.retryGroup(
                            err.groupId,
                            settings.qty,
                            settings.outputFolder
                          );
                          syncState(fresh);
                        } finally {
                          setRunLock(false);
                        }
                      }}
                    >
                      Retry
                    </button>
                    <button
                      type="button"
                      className="btn"
                      onClick={() => {
                        setTab('Profiles');
                        setExpanded((prev) => new Set(prev).add(err.groupId));
                      }}
                    >
                      Update profile
                    </button>
                  </div>
                </div>
                <div className="error-text">{err.reason}</div>
              </div>
                  ))}
                </div>
              ));
            })()
          )}
        </div>
      )}

      {tab === 'History' && (
        <div className="panel-card">
          <div className="actions" style={{ marginTop: 0 }}>
            <h2 style={{ margin: 0 }}>Download history</h2>
            <button
              type="button"
              className="btn"
              disabled={isRunning}
              title="Clear download cache so profiles can re-download latest videos"
              onClick={async () => {
                const fresh = await bridge.resetDownloadCache();
                syncState(fresh);
                setToast('Download cache reset. All profiles are ready to re-scan.');
              }}
            >
              Reset Download Cache
            </button>
          </div>
          {history.length === 0 ? (
            <div className="rule">No downloads yet.</div>
          ) : (
            history.map((item) => (
              <div className="file-row" key={item.id}>
                <div>
                  <b>{item.title}</b>
                  <small>
                    {item.groupName} · @{item.sourceHandle} · {item.sourceTab} · ID: {item.mediaId} ·{' '}
                    {item.savedAt}
                  </small>
                  <small>{item.filePath}</small>
                </div>
                <button
                  type="button"
                  className="btn"
                  onClick={() => void bridge.openFolder(item.filePath)}
                >
                  Open folder
                </button>
              </div>
            ))
          )}
        </div>
      )}

      {menuTarget && (
        <AnchoredMenu
          anchorEl={menuTarget.anchorEl}
          group={menuTarget.group}
          source={menuTarget.source}
          sourceIndex={menuTarget.sourceIndex}
          onClose={closeMenu}
          onEditNickname={async (sourceId, nickname) => {
            const fresh = await bridge.editNickname(sourceId, nickname);
            syncState(fresh);
          }}
          onMoveSub={async (groupId, sourceId, direction) => {
            const fresh = await bridge.moveSubProfile(groupId, sourceId, direction);
            syncState(fresh);
          }}
          onReplaceMain={async (groupId, payload) => {
            const fresh = await bridge.replaceMainProfile(groupId, payload);
            syncState(fresh);
          }}
          onDeleteSub={async (groupId, sourceId) => {
            const fresh = await bridge.deleteSubProfile(groupId, sourceId);
            syncState(fresh);
          }}
          onDeleteMain={async (groupId, options) => {
            const fresh = await bridge.deleteMainProfile(groupId, options);
            syncState(fresh);
          }}
          onDeleteGroup={async (groupId) => {
            const fresh = await bridge.deleteGroup(groupId);
            syncState(fresh);
          }}
          onSetGroupMode={async (groupId, mode) => {
            const fresh = await bridge.setGroupMode(groupId, mode);
            syncState(fresh);
          }}
        />
      )}
    </div>
  );
}
