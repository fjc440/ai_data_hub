# Terminal Panel Design Notes

> Design reference for the `showControls` / `showFileNavPath` flow.
> Updated progressively as the root cause of the file-preview race is explored.

---

## Architecture Overview

### Stores involved

| Store | Type | Purpose |
|---|---|---|
| `showControls` | `writable<boolean>` | Controls right-panel visibility (pane expand/collapse) |
| `showFileNavPath` | `writable<string\|null>` | One-shot "navigate to this file" signal; consumed by FileNav on receipt |
| `showFileNavDir` | `writable<string\|null>` | One-shot "refresh if this dir is visible" signal |
| `selectedTerminalId` | `writable<string\|null>` | Which terminal connection is active |

### Component hierarchy for the right panel

```
Chat.svelte
  └── ChatControls.svelte
        ├── Drawer (mobile) {#if $mobile}
        │     └── {#if activeTab === 'files' && $selectedTerminalId}
        │           └── FileNav.svelte
        └── Pane (desktop)
              └── {#if $showControls}
                    └── {#if activeTab === 'files' && $selectedTerminalId}
                          └── FileNav.svelte
```

**Key consequence**: FileNav mounts/unmounts on every `showControls` toggle (desktop). This
means its `onMount` subscription lifecycle re-runs each time the panel opens.

---

## Entry Points That Open the Panel

### 1. `terminal:display_file` event (via tool call)
- Source: `Chat.svelte → terminalEventHandler`
- Flow: event fires → `showControls.set(true)` → `showFileNavPath.set(path)`
- Triggered by the Python tool `acc_custom_doc_tool.py` during an active conversation

### 2. `terminal-preview://` link click
- Source: `MarkdownInlineTokens.svelte → handleLinkClick`
- Flow: click → `showControls.set(true)` → `showFileNavPath.set(path)` → **+200ms retry**
- The retry exists because FileNav may not be mounted yet when the first emission fires

### 3. Direct tab click
- Source: ChatControls tab bar
- Flow: user clicks Files tab → `activeTab = 'files'`
- Does NOT set `showFileNavPath`; FileNav mounts and loads saved cwd via `onMount` fallback

---

## FileNav Mount/Unmount Lifecycle

### On mount (`onMount`):
1. `showFileNavPath.subscribe(callback)` — fires synchronously with current store value
2. If store value is non-null: load dir + open file → set `handledDisplayFile = true`
3. If `handledDisplayFile` is false: run fallback — fetch session cwd, then `loadDir(savedPath)`
4. `mounted = true` — enables the reactive terminal/chat-change watcher

### On unmount (cleanup):
- Unsubscribes from `showFileNavPath`, `showFileNavDir`, keyboard/visibility events
- Module-level `savedPath` and `prevTerminalUrl` **persist** across mount/unmount cycles

### Module-level state (persists across mounts):
- `savedPath` — last browsed directory; used as fallback on next mount
- `prevTerminalUrl` — used to detect terminal changes in the reactive block
- `mounted` — boolean flag; prevents reactive block from running before `onMount` completes

---

## The File-Preview Race (Root Cause Investigation)

### Symptom
After closing the panel and clicking a `terminal-preview://` link:
- Panel opens, directory loads correctly
- File preview does **not** show (`selectedFile` ends up `null`)
- Log: `[FileNav] openEntry done` appears, but screenshot shows directory listing

### Root cause hypothesis
Two mechanisms that can cause `loadDir(savedPath)` to run **after** `openEntry` sets `selectedFile`:

**Hypothesis A — Two concurrent `onMount` calls (HMR or Svelte flush race):**
- First `onMount`: subscription fires with path → `handledDisplayFile = true` → async loadDir starts
- `showFileNavPath.set(null)` triggers a Svelte reactive flush
- This flush causes a second `onMount` to fire before the first completes
- Second `onMount`'s `handledDisplayFile` is a **local variable**, starts `false`
- Second `onMount`'s subscription fires with `null` (store already cleared)
- `handledDisplayFile` stays `false` → fallback `loadDir(savedPath)` runs
- `loadDir` always does `selectedFile = null` at line 354 → file preview gone

**Hypothesis B — Reactive block fires after `mounted = true`:**
- The `$: { ... if (mounted && terminal) { ... loadDir(savedPath) } }` block
- When `mounted = true` is set, the block re-runs
- Under certain timing, `terminalChanged` or `chatChanged` might be unexpectedly true
- This would fire `loadDir(savedPath)`, resetting `selectedFile = null`

**Evidence:**
- `loadDir` at `FileNav.svelte:354` unconditionally sets `selectedFile = null`
- Log shows `openEntry done` before the reset, confirming a second `loadDir` runs after `openEntry`

### Current workaround
Double-firing `showFileNavPath.set(path)` from `MarkdownInlineTokens.svelte` with a 200ms delay:
```js
showControls.set(true);
showFileNavPath.set(path);
setTimeout(() => {
    showFileNavPath.set(path);
}, 200);
```
If the first emission is consumed before FileNav finishes mounting (race), the second emission
arrives 200ms later when FileNav is stable and handles it correctly.

**Downside**: If the first emission worked, the second causes a redundant reload/re-navigate to
the same file 200ms later (minor flicker). Acceptable for now.

---

## Proposed Proper Fix (not yet implemented)

Replace the per-`onMount` local `handledDisplayFile` flag with module-level state so that a
second `onMount` (if triggered) can see that the first already consumed the path:

```js
// module-level
let displayFilePending = false;

onMount(async () => {
    const unsubFileNav = showFileNavPath.subscribe(async (filePath) => {
        if (!filePath || !selectedTerminal) return;
        if (displayFilePending) return; // already handled by a concurrent onMount
        displayFilePending = true;
        showFileNavPath.set(null);
        // ... loadDir + openEntry ...
        displayFilePending = false;
    });

    if (!displayFilePending) {
        // fallback: load session cwd
    }

    return () => {
        displayFilePending = false; // reset on unmount
        unsubFileNav();
        // ...
    };
});
```

**Why this works:**
- First `onMount` sets `displayFilePending = true` synchronously (before first `await`)
- Second `onMount`'s fallback check sees `displayFilePending = true` → skips `loadDir(savedPath)` ✓
- Second `onMount`'s subscription callback returns early via the guard → no double-load ✓
- Cleanup resets the flag so future opens start fresh ✓

---

## Key Invariants to Preserve

1. **`showFileNavPath` is one-shot**: always clear to `null` immediately after reading it.
2. **`showControls.set(false)` must clear `showFileNavPath`**: prevents stale path from
   being applied on the next panel open. Implemented in `Chat.svelte:showControlsSubscribe`.
3. **`showFileNavPath.set(null)` on chat navigation**: prevents stale cross-chat path.
   Implemented in `Chat.svelte:navigateHandler` and `initNewChat`.
4. **No auto-open on terminal selection**: the reactive block in `ChatControls.svelte` that
   previously called `showControls.set(true)` on terminal select was removed.
5. **No restore of last terminal file on chat load**: `autoPreviewLastTerminalFile()` removed.
6. **`mounted` flag**: prevents the reactive terminal/chat-change watcher from running before
   `onMount` completes, avoiding a spurious `loadDir` on initial render.
