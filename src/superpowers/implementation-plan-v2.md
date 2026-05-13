# Implementation Plan v2

> Continuation of AI Data Hub UI customization — phases 1–8 complete; this plan covers remaining gaps found in browser audit.

---

## Phase A: Foundation Fixes

| # | Task | Status | Files |
|---|------|--------|-------|
| A.1 | Font stack: put Inter first in `--font-primary` stack | Done | `src/tailwind.css` |
| A.2 | Logo URL: change `{WEBUI_BASE_URL}/static/lenovo-logo.png` → `/static/lenovo-logo.png` | Done | `src/lib/components/layout/Sidebar.svelte` |
| A.3 | i18n: trim `languages.json` to en-US + zh-CN only | Done | `src/lib/i18n/locales/languages.json` |

## Phase B: Sidebar Refinements

| # | Task | Status | Files |
|---|------|--------|-------|
| B.1 | Hide sidebar collapse toggle button completely (both expanded-state btn & collapsed-state reopen) | Done | `src/lib/components/layout/Sidebar.svelte` |
| B.2 | RECENTS label: add `labelClassName` prop to `Folder.svelte`; pass `"text-[11px] font-semibold text-[#999] uppercase tracking-wider"` from Sidebar | Done | `src/lib/components/common/Folder.svelte`, `src/lib/components/layout/Sidebar.svelte` |
| B.3 | Footer name alignment: remove `self-center` from name/subtitle wrapper div | Done | `src/lib/components/layout/Sidebar.svelte` |
| B.4 | ChatMenu: hide Download, Archive, Clone, Move to Folder items | Done | `src/lib/components/layout/Sidebar/ChatMenu.svelte` |

## Phase C: Navbar Fixes

| # | Task | Status | Files |
|---|------|--------|-------|
| C.1 | Navbar: solid `bg-white border-b border-[#f0f0f0]`; gradient div always invisible | Done | `src/lib/components/chat/Navbar.svelte` |
| C.2 | Hide EllipsisHorizontal "more" menu block in Navbar | Done | `src/lib/components/chat/Navbar.svelte` |
| C.3 | Share button: `shareEnabled={!!history.currentId}` — already set, verified | Done | `src/lib/components/chat/Chat.svelte` |

## Phase D: Composer Fixes

| # | Task | Status | Files |
|---|------|--------|-------|
| D.1 | Replace `InputMenu` (PlusAlt `+` icon) with plain `Clip` paperclip button | Done | `src/lib/components/chat/MessageInput.svelte` |
| D.2 | Hide `IntegrationsMenu` component block | Done | `src/lib/components/chat/MessageInput.svelte` |
| D.3 | Hide voice/dictate buttons; always show send button | Done | `src/lib/components/chat/MessageInput.svelte` |

## Phase E: Chat Detail

| # | Task | Status | Files |
|---|------|--------|-------|
| E.1 | Message container: change per-message `mb-3` → `mb-6` for wider gap | Done | `src/lib/components/chat/Messages/Message.svelte` |
| E.2 | Thinking/reasoning block (Collapsible): update default buttonClassName to `text-[13px]` | Done | `src/lib/components/common/Collapsible.svelte` |
| E.3 | Chat topbar: solid `bg-white border-b border-[#f0f0f0]` | Done | `src/lib/components/chat/Navbar.svelte` (C.1) |

## Phase F: Polish

| # | Task | Status | Files |
|---|------|--------|-------|
| F.1 | Placeholder: `margin-top: -10vh` — already present, verified | Done | `src/lib/components/chat/Placeholder.svelte` |
| F.2 | Global audit: key borders use `#e5e5e5` / `#f0f0f0` — verified correct | Done | `src/app.css`, key components |

---

## Key Decisions (v2)

- **Collapse button**: completely hidden (`hidden` class), not greyed out
- **RECENTS label**: new `labelClassName` prop on `Folder.svelte` inner button (not CSS override) for clean reuse
- **Paperclip**: plain `<button>` element, no menu, calls `filesInputElement.click()` directly
- **Topbar**: solid white with bottom border replaces the existing `-mb-12` approach
- **Message gap**: `gap-6` on container, remove per-message `mb-3`
- **i18n**: languages.json trimmed to 2 entries (en-US, zh-CN) only
