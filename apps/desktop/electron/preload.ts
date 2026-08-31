import { contextBridge, ipcRenderer, webFrame, webUtils } from 'electron'

// Which translucency the OS can back. Asked synchronously because the renderer
// needs it before its first paint, and answered by main because deciding it
// needs `os.release()` — a sandboxed preload may only require electron, events,
// timers and url, so importing node:os here throws before contextBridge runs
// and takes the ENTIRE bridge down with it (window.sentinelDesktop undefined =>
// "Desktop IPC bridge is unavailable"). No reply means no glass, which degrades
// to an ordinary opaque window rather than a page thinned over nothing.
const translucencySupport = ipcRenderer.sendSync('sentinel:translucency:support')

contextBridge.exposeInMainWorld('sentinelDesktop', {
  glassSupported: translucencySupport?.glass === true,
  translucencySupported: translucencySupport?.translucency === true,
  getConnection: profile => ipcRenderer.invoke('sentinel:connection', profile),
  // Registry-scoped backend resolution: { connectionId, profile } → descriptor.
  getConnectionFor: payload => ipcRenderer.invoke('sentinel:connection:for', payload),
  getProfileRoutes: profiles => ipcRenderer.invoke('sentinel:plugin-profile-routes', profiles),
  revalidateConnection: () => ipcRenderer.invoke('sentinel:connection:revalidate'),
  touchBackend: profile => ipcRenderer.invoke('sentinel:backend:touch', profile),
  getGatewayWsUrl: profile => ipcRenderer.invoke('sentinel:gateway:ws-url', profile),
  // Registry-scoped fresh WS URL: { connectionId, profile } → result shape of
  // getGatewayWsUrl, minted against that connection's backend.
  getGatewayWsUrlFor: payload => ipcRenderer.invoke('sentinel:gateway:ws-url-for', payload),
  // Union agent roster across every registered connection.
  getAgentRoster: () => ipcRenderer.invoke('sentinel:agents:roster'),
  openSessionWindow: (sessionId, opts) => ipcRenderer.invoke('sentinel:window:openSession', sessionId, opts),
  openSessionInTerminal: (sessionId, opts) => ipcRenderer.invoke('sentinel:window:openInTerminal', sessionId, opts),
  openWindow: () => ipcRenderer.invoke('sentinel:window:openInstance'),
  claimAmbientCue: key => ipcRenderer.invoke('sentinel:ambient:claim', key),
  wakeIndicator: {
    getState: () => ipcRenderer.invoke('sentinel:wake-indicator:get'),
    setState: state => ipcRenderer.send('sentinel:wake-indicator:set', state),
    onState: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('sentinel:wake-indicator:state', listener)

      return () => ipcRenderer.removeListener('sentinel:wake-indicator:state', listener)
    }
  },
  petOverlay: {
    // Main renderer → main process: window lifecycle + drag. `request` is
    // `{ bounds, screen }`; resolves with the screen bounds it actually used.
    open: request => ipcRenderer.invoke('sentinel:pet-overlay:open', request),
    close: () => ipcRenderer.invoke('sentinel:pet-overlay:close'),
    setBounds: bounds => ipcRenderer.send('sentinel:pet-overlay:set-bounds', bounds),
    setIgnoreMouse: ignore => ipcRenderer.send('sentinel:pet-overlay:ignore-mouse', ignore),
    // Flip the overlay focusable (and focus it) while the composer needs keys.
    setFocusable: focusable => ipcRenderer.send('sentinel:pet-overlay:set-focusable', focusable),
    // Main renderer → overlay (forwarded by main): push the latest pet state.
    pushState: payload => ipcRenderer.send('sentinel:pet-overlay:state', payload),
    // Overlay → main renderer (forwarded by main): pop back in / composer submit.
    control: payload => ipcRenderer.send('sentinel:pet-overlay:control', payload),
    // Overlay subscribes to state pushes.
    onState: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('sentinel:pet-overlay:state', listener)

      return () => ipcRenderer.removeListener('sentinel:pet-overlay:state', listener)
    },
    // Main renderer subscribes to overlay control messages.
    onControl: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('sentinel:pet-overlay:control', listener)

      return () => ipcRenderer.removeListener('sentinel:pet-overlay:control', listener)
    }
  },
  // HUD mode: the chrome-free floating chat. A full app renderer (own gateway)
  // sized as a floating bar, so it mounts the real composer. Main owns the
  // window; `onChanged` keeps every window's toggle truthful.
  hud: {
    open: request => ipcRenderer.invoke('sentinel:hud:open', request),
    close: () => ipcRenderer.invoke('sentinel:hud:close'),
    setIgnoreMouse: ignore => ipcRenderer.send('sentinel:hud:ignore-mouse', ignore),
    moveBy: delta => ipcRenderer.send('sentinel:hud:move-by', delta),
    setBounds: bounds => ipcRenderer.send('sentinel:hud:set-bounds', bounds),
    // Whether the band covers the window below the bar. Main pairs it with the
    // user's translucency setting to decide the native frost (macOS vibrancy /
    // Windows 11 DWM backdrop) — see hudFrostFor.
    setFrost: showing => ipcRenderer.invoke('sentinel:hud:frost', showing),
    // The HUD tells main which session it is on; main hands that back to the
    // app window when the HUD closes, so the app can re-home onto it.
    setSession: sessionId => ipcRenderer.send('sentinel:hud:session', sessionId),
    onGoto: callback => {
      const listener = (_event, sessionId) => callback(sessionId)
      ipcRenderer.on('sentinel:hud:goto', listener)

      return () => ipcRenderer.removeListener('sentinel:hud:goto', listener)
    },
    onChanged: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('sentinel:hud:changed', listener)

      return () => ipcRenderer.removeListener('sentinel:hud:changed', listener)
    },
    // Linux only, and silent elsewhere: where the cursor is, in page
    // coordinates, or null when it has left the window. Stands in for the
    // mousemove that `setIgnoreMouseEvents(true, { forward: true })` delivers on
    // macOS and Windows but not here.
    onCursor: callback => {
      const listener = (_event, point) => callback(point)
      ipcRenderer.on('sentinel:hud:cursor', listener)

      return () => ipcRenderer.removeListener('sentinel:hud:cursor', listener)
    }
  },
  // Quick Entry: the global-hotkey mini composer window. Main owns the OS
  // shortcut + the persisted preference; the quick window only captures text
  // and hands it back, and the primary renderer submits it through the normal
  // prompt path.
  quickEntry: {
    getSettings: () => ipcRenderer.invoke('sentinel:quick-entry:settings:get'),
    setSettings: patch => ipcRenderer.invoke('sentinel:quick-entry:settings:set', patch),
    submit: payload => ipcRenderer.send('sentinel:quick-entry:submit', payload),
    dismiss: () => ipcRenderer.send('sentinel:quick-entry:dismiss'),
    // Primary renderer → main → quick window: gateway connection state + the
    // recent-session options the target picker offers. Main caches the latest
    // payload so a freshly spawned quick window starts from truth.
    pushState: payload => ipcRenderer.send('sentinel:quick-entry:state', payload),
    // Quick window subscribes to those pushes.
    onState: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('sentinel:quick-entry:state', listener)

      return () => ipcRenderer.removeListener('sentinel:quick-entry:state', listener)
    },
    // Main → primary renderer: a submit captured by the quick window.
    onSubmit: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('sentinel:quick-entry:submit', listener)

      return () => ipcRenderer.removeListener('sentinel:quick-entry:submit', listener)
    },
    // Main → quick window: you were just summoned (reset draft + refocus).
    onShown: callback => {
      const listener = () => callback()
      ipcRenderer.on('sentinel:quick-entry:shown', listener)

      return () => ipcRenderer.removeListener('sentinel:quick-entry:shown', listener)
    }
  },
  getBootProgress: () => ipcRenderer.invoke('sentinel:boot-progress:get'),
  getConnectionConfig: profile => ipcRenderer.invoke('sentinel:connection-config:get', profile),
  saveConnectionConfig: payload => ipcRenderer.invoke('sentinel:connection-config:save', payload),
  applyConnectionConfig: payload => ipcRenderer.invoke('sentinel:connection-config:apply', payload),
  testConnectionConfig: payload => ipcRenderer.invoke('sentinel:connection-config:test', payload),
  // v2 multi-connection registry: named agent sources (local / remote / cloud / ssh).
  connections: {
    list: () => ipcRenderer.invoke('sentinel:connections:list'),
    save: payload => ipcRenderer.invoke('sentinel:connections:save', payload),
    remove: id => ipcRenderer.invoke('sentinel:connections:remove', id),
    setPrimary: id => ipcRenderer.invoke('sentinel:connections:set-primary', id),
    setLaunchMode: mode => ipcRenderer.invoke('sentinel:connections:set-launch-mode', mode),
    setLastUsed: id => ipcRenderer.invoke('sentinel:connections:set-last-used', id),
    test: id => ipcRenderer.invoke('sentinel:connections:test', id),
    // Fan out `sentinel update` to every eligible registered connection.
    // Optional excludeIds skips rows the caller updates through another path.
    updateAll: options => ipcRenderer.invoke('sentinel:connections:update-all', options),
    // Registry lifecycle push (main → renderer): a connection was removed or
    // materially edited, so secondaries scoped to it must be disposed (and,
    // for edits, re-dialed at the new target).
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('sentinel:connections:changed', listener)

      return () => ipcRenderer.removeListener('sentinel:connections:changed', listener)
    }
  },
  sshConfigHosts: () => ipcRenderer.invoke('sentinel:ssh-config:hosts'),
  sshResolveHost: host => ipcRenderer.invoke('sentinel:ssh-config:resolve', host),
  probeConnectionConfig: remoteUrl => ipcRenderer.invoke('sentinel:connection-config:probe', remoteUrl),
  oauthLoginConnectionConfig: remoteUrl => ipcRenderer.invoke('sentinel:connection-config:oauth-login', remoteUrl),
  oauthLogoutConnectionConfig: remoteUrl => ipcRenderer.invoke('sentinel:connection-config:oauth-logout', remoteUrl),
  // Sentinel Cloud: one portal login powers discovery + silent per-agent sign-in
  // (cloud-auto-discovery Phase 3).
  cloud: {
    status: () => ipcRenderer.invoke('sentinel:cloud:status'),
    login: () => ipcRenderer.invoke('sentinel:cloud:login'),
    logout: () => ipcRenderer.invoke('sentinel:cloud:logout'),
    discover: org => ipcRenderer.invoke('sentinel:cloud:discover', org),
    agentSignIn: dashboardUrl => ipcRenderer.invoke('sentinel:cloud:agent-sign-in', dashboardUrl)
  },
  profile: {
    get: () => ipcRenderer.invoke('sentinel:profile:get'),
    set: name => ipcRenderer.invoke('sentinel:profile:set', name)
  },
  api: request => ipcRenderer.invoke('sentinel:api', request),
  notify: payload => ipcRenderer.invoke('sentinel:notify', payload),
  requestMicrophoneAccess: () => ipcRenderer.invoke('sentinel:requestMicrophoneAccess'),
  readWindowBelow: () => ipcRenderer.invoke('sentinel:window:readBelow'),
  readFileDataUrl: filePath => ipcRenderer.invoke('sentinel:readFileDataUrl', filePath),
  readFileDataUrlForAttach: filePath => ipcRenderer.invoke('sentinel:readFileDataUrlForAttach', filePath),
  dataUrlReadMax: {
    get: () => ipcRenderer.invoke('sentinel:data-url-read-max:get'),
    set: maxMb => ipcRenderer.invoke('sentinel:data-url-read-max:set', maxMb)
  },
  readFileText: filePath => ipcRenderer.invoke('sentinel:readFileText', filePath),
  selectPaths: options => ipcRenderer.invoke('sentinel:selectPaths', options),
  selectSavePath: options => ipcRenderer.invoke('sentinel:selectSavePath', options),
  writeClipboard: text => ipcRenderer.invoke('sentinel:writeClipboard', text),
  readClipboard: () => ipcRenderer.invoke('sentinel:readClipboard'),
  saveGatewayFile: payload => ipcRenderer.invoke('sentinel:saveGatewayFile', payload),
  saveImageFromUrl: url => ipcRenderer.invoke('sentinel:saveImageFromUrl', url),
  contextMenuEdit: command => ipcRenderer.invoke('sentinel:context-menu:edit', command),
  contextMenuCopyImage: () => ipcRenderer.invoke('sentinel:context-menu:copy-image'),
  contextMenuSpellcheck: action => ipcRenderer.invoke('sentinel:context-menu:spellcheck', action),
  contextMenuGuestAddWord: payload => ipcRenderer.invoke('sentinel:context-menu:guest-add-word', payload),
  onContextMenuSpellcheck: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:context-menu-spellcheck', listener)

    return () => ipcRenderer.removeListener('sentinel:context-menu-spellcheck', listener)
  },
  saveImageBuffer: (data, ext) => ipcRenderer.invoke('sentinel:saveImageBuffer', { data, ext }),
  saveClipboardImage: () => ipcRenderer.invoke('sentinel:saveClipboardImage'),
  getPathForFile: file => {
    try {
      return webUtils.getPathForFile(file) || ''
    } catch {
      return ''
    }
  },
  normalizePreviewTarget: (target, baseDir) => ipcRenderer.invoke('sentinel:normalizePreviewTarget', target, baseDir),
  watchPreviewFile: url => ipcRenderer.invoke('sentinel:watchPreviewFile', url),
  watchDirectory: dir => ipcRenderer.invoke('sentinel:watchDirectory', dir),
  stopPreviewFileWatch: id => ipcRenderer.invoke('sentinel:stopPreviewFileWatch', id),
  setActiveWork: payload => ipcRenderer.send('sentinel:active-work', payload),
  setTitleBarTheme: payload => ipcRenderer.send('sentinel:titlebar-theme', payload),
  setNativeTheme: mode => ipcRenderer.send('sentinel:native-theme', mode),
  setTranslucency: payload => ipcRenderer.send('sentinel:translucency', payload),
  setKeepAwake: on => ipcRenderer.send('sentinel:keep-awake', on),
  setDisableF12: blocked => ipcRenderer.send('sentinel:devtools:disable-f12', blocked),
  setPreviewShortcutActive: active => ipcRenderer.send('sentinel:previewShortcutActive', Boolean(active)),
  openExternal: url => ipcRenderer.invoke('sentinel:openExternal', url),
  openPreviewInBrowser: url => ipcRenderer.invoke('sentinel:openPreviewInBrowser', url),
  reachPreviewUrl: url => ipcRenderer.invoke('sentinel:preview:reach', url),
  fetchLinkTitle: url => ipcRenderer.invoke('sentinel:fetchLinkTitle', url),
  resolveFavicon: url => ipcRenderer.invoke('sentinel:resolveFavicon', url),
  sanitizeWorkspaceCwd: cwd => ipcRenderer.invoke('sentinel:workspace:sanitize', cwd),
  settings: {
    getDefaultProjectDir: () => ipcRenderer.invoke('sentinel:setting:defaultProjectDir:get'),
    setDefaultProjectDir: dir => ipcRenderer.invoke('sentinel:setting:defaultProjectDir:set', dir),
    pickDefaultProjectDir: () => ipcRenderer.invoke('sentinel:setting:defaultProjectDir:pick')
  },
  zoom: {
    // Current zoom of this window, as { level, percent }.
    get: () => ipcRenderer.invoke('sentinel:zoom:get'),
    // Synchronous zoom factor (1 = 100%). Coordinate math needs it in the
    // same tick as the event it converts, so no IPC round-trip here.
    factor: () => webFrame.getZoomFactor(),
    setPercent: percent => ipcRenderer.send('sentinel:zoom:set-percent', percent),
    // Fires on every zoom change, including the Ctrl/Cmd +/-/0 shortcuts,
    // so the settings UI can stay in sync with the keyboard.
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('sentinel:zoom:changed', listener)

      return () => ipcRenderer.removeListener('sentinel:zoom:changed', listener)
    }
  },
  revealLogs: () => ipcRenderer.invoke('sentinel:logs:reveal'),
  getRecentLogs: () => ipcRenderer.invoke('sentinel:logs:recent'),
  // Fire-and-forget: persists a renderer error-boundary catch (with component
  // stack) to desktop.log so crashes survive the window (#79428).
  reportRendererError: report => ipcRenderer.send('sentinel:logs:renderer-error', report),
  readDir: dirPath => ipcRenderer.invoke('sentinel:fs:readDir', dirPath),
  gitRoot: startPath => ipcRenderer.invoke('sentinel:fs:gitRoot', startPath),
  revealPath: targetPath => ipcRenderer.invoke('sentinel:fs:reveal', targetPath),
  openDir: dirPath => ipcRenderer.invoke('sentinel:fs:openDir', dirPath),
  desktopPluginsRoot: () => ipcRenderer.invoke('sentinel:fs:desktopPluginsRoot'),
  logsRoot: () => ipcRenderer.invoke('sentinel:fs:logsRoot'),
  agentPluginsRoot: () => ipcRenderer.invoke('sentinel:fs:agentPluginsRoot'),
  renamePath: (targetPath, newName) => ipcRenderer.invoke('sentinel:fs:rename', targetPath, newName),
  writeTextFile: (filePath, content) => ipcRenderer.invoke('sentinel:fs:writeText', filePath, content),
  trashPath: targetPath => ipcRenderer.invoke('sentinel:fs:trash', targetPath),
  git: {
    worktreeList: repoPath => ipcRenderer.invoke('sentinel:git:worktreeList', repoPath),
    worktreeAdd: (repoPath, options) => ipcRenderer.invoke('sentinel:git:worktreeAdd', repoPath, options),
    worktreeRemove: (repoPath, worktreePath, options) =>
      ipcRenderer.invoke('sentinel:git:worktreeRemove', repoPath, worktreePath, options),
    branchSwitch: (repoPath, branch) => ipcRenderer.invoke('sentinel:git:branchSwitch', repoPath, branch),
    branchList: repoPath => ipcRenderer.invoke('sentinel:git:branchList', repoPath),
    baseBranchList: repoPath => ipcRenderer.invoke('sentinel:git:baseBranchList', repoPath),
    repoStatus: repoPath => ipcRenderer.invoke('sentinel:git:repoStatus', repoPath),
    fileDiff: (repoPath, filePath) => ipcRenderer.invoke('sentinel:git:fileDiff', repoPath, filePath),
    scanRepos: (roots, options) => ipcRenderer.invoke('sentinel:git:scanRepos', roots, options),
    review: {
      list: (repoPath, scope, baseRef) => ipcRenderer.invoke('sentinel:git:review:list', repoPath, scope, baseRef),
      diff: (repoPath, filePath, scope, baseRef, staged) =>
        ipcRenderer.invoke('sentinel:git:review:diff', repoPath, filePath, scope, baseRef, staged),
      stage: (repoPath, filePath) => ipcRenderer.invoke('sentinel:git:review:stage', repoPath, filePath),
      unstage: (repoPath, filePath) => ipcRenderer.invoke('sentinel:git:review:unstage', repoPath, filePath),
      revert: (repoPath, filePath) => ipcRenderer.invoke('sentinel:git:review:revert', repoPath, filePath),
      revParse: (repoPath, ref) => ipcRenderer.invoke('sentinel:git:review:revParse', repoPath, ref),
      commit: (repoPath, message, push) => ipcRenderer.invoke('sentinel:git:review:commit', repoPath, message, push),
      commitContext: repoPath => ipcRenderer.invoke('sentinel:git:review:commitContext', repoPath),
      push: repoPath => ipcRenderer.invoke('sentinel:git:review:push', repoPath),
      shipInfo: repoPath => ipcRenderer.invoke('sentinel:git:review:shipInfo', repoPath),
      prList: (repoPath, branches, numbers) =>
        ipcRenderer.invoke('sentinel:git:review:prList', repoPath, branches, numbers),
      fetchPrComment: (repoPath, url) => ipcRenderer.invoke('sentinel:git:review:fetchPrComment', repoPath, url),
      createPr: repoPath => ipcRenderer.invoke('sentinel:git:review:createPr', repoPath)
    }
  },
  terminal: {
    cwd: id => ipcRenderer.invoke('sentinel:terminal:cwd', id),
    dispose: id => ipcRenderer.invoke('sentinel:terminal:dispose', id),
    resize: (id, size) => ipcRenderer.invoke('sentinel:terminal:resize', id, size),
    start: options => ipcRenderer.invoke('sentinel:terminal:start', options),
    write: (id, data) => ipcRenderer.invoke('sentinel:terminal:write', id, data),
    onData: (id, callback) => {
      const channel = `sentinel:terminal:${id}:data`
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on(channel, listener)

      return () => ipcRenderer.removeListener(channel, listener)
    },
    onExit: (id, callback) => {
      const channel = `sentinel:terminal:${id}:exit`
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on(channel, listener)

      return () => ipcRenderer.removeListener(channel, listener)
    }
  },
  onClosePreviewRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('sentinel:close-preview-requested', listener)

    return () => ipcRenderer.removeListener('sentinel:close-preview-requested', listener)
  },
  onPreviewNav: callback => {
    const listener = (_event, command) => callback(command)
    ipcRenderer.on('sentinel:preview-nav', listener)

    return () => ipcRenderer.removeListener('sentinel:preview-nav', listener)
  },
  onOpenFolderRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('sentinel:open-folder-requested', listener)

    return () => ipcRenderer.removeListener('sentinel:open-folder-requested', listener)
  },
  onOpenUpdatesRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('sentinel:open-updates', listener)

    return () => ipcRenderer.removeListener('sentinel:open-updates', listener)
  },
  onDeepLink: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:deep-link', listener)

    return () => ipcRenderer.removeListener('sentinel:deep-link', listener)
  },
  signalDeepLinkReady: () => ipcRenderer.invoke('sentinel:deep-link-ready'),
  probePluginRepo: payload => ipcRenderer.invoke('sentinel:plugin:probe', payload),
  installDesktopPlugin: payload => ipcRenderer.invoke('sentinel:plugin:installDesktop', payload),
  onWindowStateChanged: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:window-state-changed', listener)

    return () => ipcRenderer.removeListener('sentinel:window-state-changed', listener)
  },
  onFocusSession: callback => {
    const listener = (_event, sessionId) => callback(sessionId)
    ipcRenderer.on('sentinel:focus-session', listener)

    return () => ipcRenderer.removeListener('sentinel:focus-session', listener)
  },
  onNotificationAction: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:notification-action', listener)

    return () => ipcRenderer.removeListener('sentinel:notification-action', listener)
  },
  onNotificationActivate: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:notification-activate', listener)

    return () => ipcRenderer.removeListener('sentinel:notification-activate', listener)
  },
  onPreviewFileChanged: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:preview-file-changed', listener)

    return () => ipcRenderer.removeListener('sentinel:preview-file-changed', listener)
  },
  onBackendExit: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:backend-exit', listener)

    return () => ipcRenderer.removeListener('sentinel:backend-exit', listener)
  },
  // Soft gateway-mode apply finished tearing down the primary backend. Renderer
  // should wipe session lists + re-dial without a window reload.
  onConnectionApplied: callback => {
    const listener = () => callback()
    ipcRenderer.on('sentinel:connection:applied', listener)

    return () => ipcRenderer.removeListener('sentinel:connection:applied', listener)
  },
  onPowerResume: callback => {
    const listener = () => callback()
    ipcRenderer.on('sentinel:power-resume', listener)

    return () => ipcRenderer.removeListener('sentinel:power-resume', listener)
  },
  // AC ↔ battery transitions; renderers slow their backstop polls on battery.
  getOnBattery: () => ipcRenderer.invoke('sentinel:power-battery:get'),
  onBatteryChanged: callback => {
    const listener = (_event, onBattery) => callback(Boolean(onBattery))
    ipcRenderer.on('sentinel:power-battery', listener)

    return () => ipcRenderer.removeListener('sentinel:power-battery', listener)
  },
  onBootProgress: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:boot-progress', listener)

    return () => ipcRenderer.removeListener('sentinel:boot-progress', listener)
  },
  // First-launch bootstrap progress -- emitted by the install.ps1 stage
  // runner in main.ts (apps/desktop/electron/bootstrap-runner.ts).
  // Renderer's install overlay subscribes to live events and queries the
  // current snapshot via getBootstrapState() to recover after a devtools
  // reload mid-bootstrap.
  getBootstrapState: () => ipcRenderer.invoke('sentinel:bootstrap:get'),
  continueBootstrapLocal: () => ipcRenderer.invoke('sentinel:bootstrap:continue-local'),
  resetBootstrap: () => ipcRenderer.invoke('sentinel:bootstrap:reset'),
  repairBootstrap: () => ipcRenderer.invoke('sentinel:bootstrap:repair'),
  cancelBootstrap: () => ipcRenderer.invoke('sentinel:bootstrap:cancel'),
  onBootstrapEvent: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('sentinel:bootstrap:event', listener)

    return () => ipcRenderer.removeListener('sentinel:bootstrap:event', listener)
  },
  getVersion: () => ipcRenderer.invoke('sentinel:version'),
  getRemoteDisplayReason: () => ipcRenderer.invoke('sentinel:get-remote-display-reason'),
  uninstall: {
    summary: () => ipcRenderer.invoke('sentinel:uninstall:summary'),
    run: mode => ipcRenderer.invoke('sentinel:uninstall:run', { mode })
  },
  updates: {
    check: () => ipcRenderer.invoke('sentinel:updates:check'),
    apply: opts => ipcRenderer.invoke('sentinel:updates:apply', opts),
    getBranch: () => ipcRenderer.invoke('sentinel:updates:branch:get'),
    setBranch: name => ipcRenderer.invoke('sentinel:updates:branch:set', name),
    onProgress: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('sentinel:updates:progress', listener)

      return () => ipcRenderer.removeListener('sentinel:updates:progress', listener)
    }
  },
  themes: {
    fetchMarketplace: id => ipcRenderer.invoke('sentinel:vscode-theme:fetch', id),
    searchMarketplace: query => ipcRenderer.invoke('sentinel:vscode-theme:search', query)
  },
  // Find-in-page (Ctrl/Cmd+F): delegates to Electron's
  // webContents.findInPage on the IPC sender's window so a Cmd+F pressed
  // in a secondary session window searches THAT window, not the primary.
  // `onFoundInPage` returns the unsubscribe fn; the renderer wires it via
  // `initFindInPageListener` in store/find-in-page.ts and tears it down
  // when the FindBar unmounts.
  findInPage: (query, options) => ipcRenderer.invoke('sentinel:find-in-page', query, options),
  stopFindInPage: () => ipcRenderer.invoke('sentinel:stop-find-in-page'),
  onFoundInPage: callback => {
    const listener = (_event, result) => callback(result)
    ipcRenderer.on('sentinel:found-in-page', listener)

    return () => ipcRenderer.removeListener('sentinel:found-in-page', listener)
  },
  // Main-process `before-input-event` forwards Ctrl/Cmd+F here so renderer
  // can open the FindBar even when the GTK compositor has already grabbed
  // the chord at the windowing layer (#81727).
  onOpenFindBarRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('sentinel:open-find-bar', listener)

    return () => ipcRenderer.removeListener('sentinel:open-find-bar', listener)
  }
})
