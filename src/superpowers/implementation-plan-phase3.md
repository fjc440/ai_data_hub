# Phase 3: Sidebar Border + Navigation Entry Points

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Unify sidebar border color with the top bar, and restructure the collapsed/expanded sidebar navigation entries so search is context-appropriate and recent chats are accessible from the collapsed state.

**Architecture:**
- Collapsed sidebar gets a new "recent chats" chat-bubble button that opens a full-height flyout panel (`RecentChatsDropdown.svelte`), positioned immediately to the right of the icon strip.
- Expanded sidebar loses the standalone Search entry; a search icon appears in the "Recents" section header instead. This requires a one-line slot addition to `Folder.svelte`.
- Border color: all sidebar `border-[#e5e5e5] dark:border-gray-850/30` → `border-[#f0f0f0] dark:border-gray-800` to match the top navbar.

**Tech Stack:** Svelte 4, Tailwind CSS v4, existing `$chats` store, existing `ChatItem` component, existing `showSearch` store, existing `Dropdown.svelte` pattern (for click-outside).

---

## File Map

| File | Action | Purpose |
|------|--------|---------|
| `src/lib/components/layout/Sidebar.svelte` | Modify | All sidebar changes |
| `src/lib/components/common/Folder.svelte` | Modify | Add `actions` named slot to nonInteractive header |
| `src/lib/components/layout/Sidebar/RecentChatsDropdown.svelte` | Create | Flyout panel with recent chats list |

---

## Task 1: Unify border color

**Files:**
- Modify: `src/lib/components/layout/Sidebar.svelte`

### What changed and why
Top navbar (`Navbar.svelte:78`) uses `border-[#f0f0f0] dark:border-gray-800`.
Sidebar currently uses `border-[#e5e5e5] dark:border-gray-850/30` (2 shades darker).
Goal: make all sidebar borders match the navbar.

There are **3 places** in `Sidebar.svelte` that carry the old border values:
1. Collapsed sidebar outer div (`~line 784`)
2. Expanded sidebar slide div (`~line 993`)
3. Sidebar footer sticky div (`~line 1566`)

- [ ] **Step 1: Update collapsed sidebar border**

In `Sidebar.svelte`, find line ~784:
```
class=" pb-2 px-2 flex flex-col justify-between ... border-e border-[#e5e5e5] dark:border-gray-850/30"
```
Change `border-[#e5e5e5]` → `border-[#f0f0f0]` and `dark:border-gray-850/30` → `dark:border-gray-800`:
```
class=" pb-2 px-2 flex flex-col justify-between ... border-e border-[#f0f0f0] dark:border-gray-800"
```

- [ ] **Step 2: Update expanded sidebar border**

Find line ~993:
```
... overflow-x-hidden border-e border-[#e5e5e5] dark:border-gray-850/30
```
Change same values:
```
... overflow-x-hidden border-e border-[#f0f0f0] dark:border-gray-800
```

- [ ] **Step 3: Update sidebar footer border**

Find line ~1566 (sticky footer div inside expanded sidebar):
```
class="px-3 py-3 sticky bottom-0 z-10 -mt-3 sidebar border-t border-[#e5e5e5] dark:border-gray-800"
```
Change `border-[#e5e5e5]` → `border-[#f0f0f0]` (dark already correct):
```
class="px-3 py-3 sticky bottom-0 z-10 -mt-3 sidebar border-t border-[#f0f0f0] dark:border-gray-800"
```

- [ ] **Step 4: Verify in browser**

Open `http://localhost:5173`. The sidebar borders (right edge of collapsed/expanded, bottom edge of sidebar footer) should look noticeably lighter and match the thin line under the top navbar.

- [ ] **Step 5: Commit**

```bash
git add src/lib/components/layout/Sidebar.svelte
git commit -m "fix(phase3): unify sidebar border color with top navbar (#f0f0f0)"
```

---

## Task 2: Add `actions` slot to Folder's nonInteractive header

**Files:**
- Modify: `src/lib/components/common/Folder.svelte`

### Why
When `nonInteractive={true}`, the Folder renders a static header with no room for extra buttons. We need to add a named slot so `Sidebar.svelte` can inject a search icon button into the Recents header row.

- [ ] **Step 1: Add the `actions` slot**

In `Folder.svelte`, the nonInteractive branch is at lines ~200–208:

Current:
```svelte
{:else if nonInteractive}
	{#if name}
		<div class="w-full py-1.5 pl-2 flex items-center text-xs font-medium {labelClassName}">
			<div class="translate-y-[0.5px] {chevron ? '' : 'pl-0.5'}">
				{name}
			</div>
		</div>
	{/if}
	<slot></slot>
```

Replace with:
```svelte
{:else if nonInteractive}
	{#if name}
		<div class="w-full py-1.5 pl-2 pr-2 flex items-center justify-between text-xs font-medium {labelClassName}">
			<div class="translate-y-[0.5px] {chevron ? '' : 'pl-0.5'}">
				{name}
			</div>
			<slot name="actions" />
		</div>
	{/if}
	<slot></slot>
```

- [ ] **Step 2: Commit**

```bash
git add src/lib/components/common/Folder.svelte
git commit -m "feat(phase3): add actions slot to Folder nonInteractive header"
```

---

## Task 3: Expanded sidebar — remove search entry, add search icon in Recents header

**Files:**
- Modify: `src/lib/components/layout/Sidebar.svelte`

### What to change
1. Remove the standalone Search button block in the expanded sidebar nav (~lines 1075–1094).
2. Add a search icon button via `slot="actions"` on the `sidebar-chats` Folder.

- [ ] **Step 1: Remove the Search button block**

In `Sidebar.svelte`, find and delete this entire block (lines ~1075–1094):
```svelte
<div class="px-2 mt-3 flex justify-center text-gray-800 dark:text-gray-200">
	<button
		id="sidebar-search-button"
		class="group grow flex h-9 items-center gap-3 rounded-xl px-3 hover:bg-[#f0f0f0] dark:hover:bg-gray-900 transition outline-none text-[#676767] dark:text-gray-400 hover:text-[#111] dark:hover:text-white"
		on:click={() => {
			showSearch.set(true);
		}}
		draggable="false"
		aria-label={$i18n.t('Search')}
	>
		<div class="self-center">
			<Search strokeWidth="2" className="size-4.5" />
		</div>

		<div class="flex flex-1 self-center translate-y-[0.5px]">
			<div class=" self-center text-[13px] font-primary">{$i18n.t('Search')}</div>
		</div>
		<HotkeyHint name="search" className=" group-hover:visible invisible" />
	</button>
</div>
```

- [ ] **Step 2: Add search icon in Recents header via slot**

Find the `sidebar-chats` Folder (around line 1341). Its opening tag currently looks like:
```svelte
<Folder
	id="sidebar-chats"
	className="px-2 mt-2 flex-1 min-h-0 flex flex-col"
	name={$i18n.t('Recents')}
	labelClassName="text-[11px] font-semibold text-[#999] uppercase tracking-wider"
	chevron={false}
	nonInteractive={true}
	on:change={...}
	...
>
```

Insert a `<svelte:fragment slot="actions">` block immediately after the opening `>` of the Folder, before the first child:
```svelte
<Folder
	id="sidebar-chats"
	...
>
	<svelte:fragment slot="actions">
		<button
			class="p-1 rounded-lg text-[#999] hover:text-[#333] dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-900 transition"
			on:click|stopPropagation={() => showSearch.set(true)}
			aria-label={$i18n.t('Search')}
		>
			<Search strokeWidth="2" className="size-3.5" />
		</button>
	</svelte:fragment>

	{#if $pinnedChats.length > 0}
	...
```

Note: `Search` is already imported in `Sidebar.svelte`. `showSearch` is already imported.

- [ ] **Step 3: Verify in browser**

Expand sidebar. Confirm:
- No Search entry below New Chat
- "RECENTS" label row has a small search icon on the right
- Clicking the search icon opens the search modal

- [ ] **Step 4: Commit**

```bash
git add src/lib/components/layout/Sidebar.svelte
git commit -m "feat(phase3): expanded sidebar — remove search entry, add search icon in Recents header"
```

---

## Task 4: Collapsed sidebar — add recent chats flyout panel

**Files:**
- Create: `src/lib/components/layout/Sidebar/RecentChatsDropdown.svelte`
- Modify: `src/lib/components/layout/Sidebar.svelte`

### Design
- A full-height fixed panel (`fixed top-0 left-[52px] h-screen w-[280px]`) appears to the right of the collapsed sidebar icon strip
- "Recents" section header
- Scrollable list using the existing `ChatItem` component
- Click-outside (on a backdrop `div`) closes the panel
- Chat items fire `on:change` → close panel + `initChatList()` in parent
- Triggered by a `ChatBubble` icon button (4th item in the collapsed sidebar, below Workspace)

### New file: `RecentChatsDropdown.svelte`

- [ ] **Step 1: Create `RecentChatsDropdown.svelte`**

Create `src/lib/components/layout/Sidebar/RecentChatsDropdown.svelte`:

```svelte
<script lang="ts">
	import { getContext, createEventDispatcher } from 'svelte';
	import { fly } from 'svelte/transition';
	import { chats } from '$lib/stores';
	import ChatItem from './ChatItem.svelte';
	import Search from '$lib/components/icons/Search.svelte';

	const i18n = getContext('i18n');
	const dispatch = createEventDispatcher();

	export let show = false;
	export let shiftKey = false;

	let selectedChatId: string | null = null;
</script>

{#if show}
	<!-- Backdrop: click-outside closes panel -->
	<!-- svelte-ignore a11y-click-events-have-key-events -->
	<!-- svelte-ignore a11y-no-static-element-interactions -->
	<div
		class="fixed inset-0 z-40"
		on:click={() => dispatch('close')}
	/>

	<!-- Flyout panel -->
	<div
		class="fixed top-0 left-[52px] h-screen w-[280px] z-50 flex flex-col
		       bg-[#f9f9f9] dark:bg-gray-950/95
		       border-e border-[#f0f0f0] dark:border-gray-800
		       shadow-lg"
		transition:fly={{ x: -16, duration: 180, opacity: 0 }}
	>
		<!-- Header -->
		<div class="px-4 pt-4 pb-2 flex items-center justify-between flex-shrink-0">
			<span class="text-[11px] font-semibold text-[#999] uppercase tracking-wider">
				{$i18n.t('Recents')}
			</span>
		</div>

		<!-- Chat list -->
		<div class="flex-1 overflow-y-auto scrollbar-hidden px-1 pb-2">
			{#if $chats}
				{#each $chats as chat, idx (`recent-dropdown-${chat?.id ?? idx}`)}
					<ChatItem
						className=""
						id={chat.id}
						title={chat.title}
						createdAt={chat.created_at}
						updatedAt={chat.updated_at}
						lastReadAt={chat.last_read_at}
						{shiftKey}
						selected={selectedChatId === chat.id}
						on:select={() => { selectedChatId = chat.id; }}
						on:unselect={() => { selectedChatId = null; }}
						on:change={() => {
							dispatch('change');
							dispatch('close');
						}}
					/>
				{/each}
			{:else}
				<div class="px-3 py-4 text-xs text-gray-400 dark:text-gray-500">
					{$i18n.t('Loading...')}
				</div>
			{/if}
		</div>
	</div>
{/if}
```

- [ ] **Step 2: Add ChatBubble button + wire up dropdown in collapsed sidebar**

In `Sidebar.svelte`, at the top of the `<script>` section, add the import:
```svelte
import RecentChatsDropdown from './Sidebar/RecentChatsDropdown.svelte';
import ChatBubble from '$lib/components/icons/ChatBubble.svelte';
```

Add a local variable for the dropdown state (near the top of the script where other `let` vars live):
```svelte
let showRecentDropdown = false;
```

In the collapsed sidebar block (`{#if !$mobile && !$showSidebar}`), after the Workspace pinned item loop, add the ChatBubble button. It goes inside the inner `<div class="-mt-[0.5px]">` block, after the `<div class="mt-2">` pinned items wrapper. The full insertion looks like:

```svelte
<div class="mt-2">
	{#each pinnedItems as itemId (itemId)}
		... (existing pinned items) ...
	{/each}
</div>

<div class="mt-0">
	<Tooltip content={$i18n.t('Recents')} placement="right">
		<button
			class="cursor-pointer flex rounded-xl hover:bg-[#e5e5e5] dark:hover:bg-gray-850 transition group {showRecentDropdown ? 'bg-[#e5e5e5] dark:bg-gray-850' : ''}"
			on:click={(e) => {
				e.stopImmediatePropagation();
				e.preventDefault();
				showRecentDropdown = !showRecentDropdown;
			}}
			aria-label={$i18n.t('Recents')}
		>
			<div class="self-center flex items-center justify-center size-9">
				<ChatBubble className="size-4.5" />
			</div>
		</button>
	</Tooltip>
</div>
```

Then, outside the `{#if !$mobile && !$showSidebar}` block but before `{#if $showSidebar}`, add the dropdown component:

```svelte
<RecentChatsDropdown
	show={showRecentDropdown && !$mobile && !$showSidebar}
	on:close={() => { showRecentDropdown = false; }}
	on:change={() => { initChatList(); }}
/>
```

- [ ] **Step 3: Verify in browser**

Open `http://localhost:5173` with sidebar collapsed.
- A chat bubble icon should appear below the Workspace icon
- Clicking it opens a full-height panel to its right listing recent chats
- Clicking a chat navigates to it and closes the panel
- Clicking anywhere outside the panel closes it
- Pressing the icon again while open closes the panel (toggle)

- [ ] **Step 4: Commit**

```bash
git add src/lib/components/layout/Sidebar/RecentChatsDropdown.svelte \
        src/lib/components/layout/Sidebar.svelte
git commit -m "feat(phase3): collapsed sidebar — add recent chats flyout panel"
```

---

## Self-Review

**Spec coverage:**
- ✅ Border 2 shades lighter → using `#f0f0f0` (matches navbar exactly, Task 1)
- ✅ Expanded: search hidden → removed in Task 3
- ✅ Expanded: search icon in Recents header → Task 3 (requires Folder slot from Task 2)
- ✅ Collapsed: search preserved → unchanged (already in collapsed sidebar)
- ✅ Collapsed: chat bubble icon → Task 4
- ✅ Collapsed: dropdown with recent chats list → Task 4 (`RecentChatsDropdown.svelte`)
- ✅ Reference image shows ChatItem-style rows with "..." context menu → using existing `ChatItem` component directly

**Dependencies:**
- Task 3 depends on Task 2 (Folder slot must exist before using it)
- Tasks 1, 2 are independent of each other
- Task 4 is independent of Tasks 2 & 3

**Placeholder scan:** None found. All code is complete.

**Type consistency:** `dispatch('close')` in `RecentChatsDropdown` matched with `on:close` in `Sidebar.svelte`. `dispatch('change')` matched with `on:change`. ✅
