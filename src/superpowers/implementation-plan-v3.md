# Implementation Plan v3 — Round-2 UI Alignment

## Status Legend
- [ ] Pending
- [>] In Progress
- [x] Done

---

## Issue 1 — Sidebar padding/rounding standardization

**Problem:** Pinned items (`#pinned-menu-items-list`) use `px-[0.4375rem]` outer + `px-2.5 py-2 rounded-2xl` link,
while New Chat/Search use `px-3` outer + `px-3 py-2 rounded-xl`. Misalignment visually.

**Fix in `Sidebar.svelte`:**
- Change pinned item wrapper: `px-[0.4375rem]` → `px-3`
- Change pinned item link classes: `rounded-2xl px-2.5` → `rounded-xl px-3`
- Add `mt-2` gap before `#pinned-menu-items-list` div

**File:** `src/lib/components/layout/Sidebar.svelte` ~line 1112–1117

- [ ] Apply fix

---

## Issue 2 — Composer single-row layout

**Problem:** MessageInput uses `flex-col` inside `message-input-container` with textarea at top and
bottom toolbar row (Clip + send). Demo shows single-row `flex items-end` with paperclip left,
textarea flex-1 center, send button right.

**Fix in `MessageInput.svelte`:**
- Restructure the inner layout: remove `flex-col`, switch to `flex items-end gap-2 px-3 py-2`
- Clip button: `flex-shrink-0` on left
- Textarea wrapper: `flex-1`
- Send button: `flex-shrink-0` on right
- Files/attachments area and queued messages stay ABOVE the flex-row (already above container)
- Remove the separate bottom bar div (~line 1610)

**File:** `src/lib/components/chat/MessageInput.svelte` ~lines 1286–1960

- [ ] Apply fix

---

## Issue 3 — SearchModal time-group headers + preview font

**Problem (Left panel):** Time-group headers ("Today", "Yesterday", etc.) shown between search results.
Demo hides them.

**Problem (Right panel):** Messages preview text too large. Demo shows smaller text.

**Fix in `SearchModal.svelte`:**
- Wrap time-group header div (~lines 342–368) in `{#if false}` to hide it without removing i18n keys
- Add `text-[12px]` or `text-xs` to the Messages preview component (~line 440 area)

**File:** `src/lib/components/layout/SearchModal.svelte`

- [ ] Hide time group headers
- [ ] Scale preview font

---

## Issue 4 — Thinking/reasoning block restyle

**Problem:** Collapsible header for `reasoning` type shows plain text. Demo shows:
`[Sparkles amber icon] [title text] [ChevronDown/Up] [duration Xs gray text]`
Expanded content: `bg-[#fafafa] border border-[#f0f0f0] rounded-xl p-3 text-[12px] text-[#676767] leading-relaxed`

**Fix A — `Collapsible.svelte` header:**
- Import `Sparkles` icon
- When `attributes?.type === 'reasoning'`: prepend `<Sparkles className="size-4 text-amber-500" strokeWidth="1.5" />`
- Move duration display to END of the header row (after chevron) as `<span class="text-[11px] text-[#bbb]">`
- Layout: `[Sparkles] [text flex-1] [Chevron] [duration]`

**Fix B — `MarkdownTokens.svelte` content wrapper:**
- Find where `<Collapsible>` is rendered for reasoning type
- Wrap `<svelte:fragment slot="content">` inner with `bg-[#fafafa] border border-[#f0f0f0] rounded-xl p-3 text-[12px] text-[#676767] leading-relaxed mt-1`

**Files:**
- `src/lib/components/common/Collapsible.svelte`
- `src/lib/components/chat/Messages/Markdown/MarkdownTokens.svelte`

- [ ] Add Sparkles icon to header
- [ ] Move duration to end of header row
- [ ] Style content wrapper in MarkdownTokens

---

## Issue 5 — New Chat icon: PencilSquare → Plus

**Problem:** Both collapsed and expanded "New Chat" buttons use `PencilSquare`. Demo uses `Plus`.

**Fix in `Sidebar.svelte`:**
- Import `Plus` from `'../icons/Plus.svelte'`
- Collapsed (~line 833): `<PencilSquare className="size-4.5" />` → `<Plus className="size-5" strokeWidth="1.5" />`
- Expanded (~line 1075): `<PencilSquare className=" size-4.5" strokeWidth="2" />` → `<Plus className="size-4" strokeWidth="1.5" />`

**File:** `src/lib/components/layout/Sidebar.svelte`

- [ ] Import Plus icon
- [ ] Replace collapsed PencilSquare
- [ ] Replace expanded PencilSquare

---

## Issue 6 — SettingsModal non-admin tab filter

**Problem:** Non-admin users see all settings tabs. Demo shows only General + Account for regular users.

**Fix in `SettingsModal.svelte`:**
- In `getAvailableSettings()` (~line 486): add early filter at top of function body:
  ```js
  if ($user?.role !== 'admin') {
    return allSettings.filter((tab) => tab.id === 'general' || tab.id === 'account');
  }
  ```

**File:** `src/lib/components/chat/SettingsModal.svelte`

- [ ] Apply tab filter

---

## Issue 7 — CodeBlock styling

**Problem:** Code block background colors are unreadable / inconsistent post-changes.
Reference: ChatGPT-style — dark header + dark code area, relaxed line-height.

**Fix in `CodeBlock.svelte`:**
- Header bar (~line 461): change `bg-white dark:bg-black` → `bg-[#1e1e1e]` and text colors to light
- Code area background: already uses `highlight.js/styles/github-dark.min.css` → keep
- Pre/code block (~line 559): set `leading-[1.7]` and `tracking-wide` (already has `text-[13px]`)
- Remove border `border-gray-100/30` or style it for dark theme consistency

**File:** `src/lib/components/chat/Messages/CodeBlock.svelte`

- [ ] Restyle header bar for dark theme
- [ ] Ensure code area uses consistent dark background

---

## Execution Order

1. Issue 5 — Quick icon swap (2 lines)
2. Issue 6 — Quick filter addition (3 lines)
3. Issue 1 — Padding/rounding (3 lines)
4. Issue 3 — SearchModal (2 small edits)
5. Issue 7 — CodeBlock styling
6. Issue 4 — Collapsible + MarkdownTokens (bigger)
7. Issue 2 — Composer restructure (biggest/riskiest)
8. Commit
