# Model Selector Visibility & Auto-Selection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** For regular users, hide the model selector when ≤1 model is available and auto-select the first model in all scenarios (new chat, cloned chat, late-loading models), leaving admin behavior unchanged.

**Architecture:** Three targeted changes across two files: (1) Navbar visibility gate, (2) Chat.svelte reactive auto-selection when models store changes, (3) Chat.svelte `loadChat()` guard to prevent empty selection when loading existing/cloned chats.

**Tech Stack:** Svelte 4 reactive statements, `$models` and `$user` stores from `$lib/stores`.

---

## File Map

| File | Change |
|------|--------|
| `src/lib/components/chat/Navbar.svelte` | Add `models` store import; extend `{#if showModelSelector}` condition |
| `src/lib/components/chat/Chat.svelte` | Add reactive stmt after line 150; add non-admin guard in `loadChat()` after line 1373 |

---

## Task 1: Gate ModelSelector visibility in Navbar

**Files:**
- Modify: `src/lib/components/chat/Navbar.svelte:5-17` (store imports)
- Modify: `src/lib/components/chat/Navbar.svelte:114` (template condition)

- [ ] **Step 1: Add `models` to the store import**

In `src/lib/components/chat/Navbar.svelte`, find the store import block (lines 5–17):

```svelte
import {
	WEBUI_NAME,
	banners,
	chatId,
	config,
	mobile,
	settings,
	showArchivedChats,
	showControls,
	showSidebar,
	temporaryChatEnabled,
	user
} from '$lib/stores';
```

Replace with:

```svelte
import {
	WEBUI_NAME,
	banners,
	chatId,
	config,
	mobile,
	models,
	settings,
	showArchivedChats,
	showControls,
	showSidebar,
	temporaryChatEnabled,
	user
} from '$lib/stores';
```

- [ ] **Step 2: Extend the ModelSelector condition**

In `src/lib/components/chat/Navbar.svelte`, find line 114:

```svelte
				{#if showModelSelector}
					<ModelSelector bind:selectedModels showSetDefault={!shareEnabled} />
				{/if}
```

Replace with:

```svelte
				{#if showModelSelector && ($user?.role === 'admin' || $models.length > 1)}
					<ModelSelector bind:selectedModels showSetDefault={!shareEnabled} />
				{/if}
```

**Logic:**
- `showModelSelector` (outer prop): existing gate, keeps share page (`s/[id]`) working as before
- `$user?.role === 'admin'`: admins always see the selector
- `$models.length > 1`: regular users see selector only with 2+ models; hidden during loading (`length=0`) and single-model state (`length=1`)

- [ ] **Step 3: Verify dev server shows correct behavior**

With dev server running at `http://localhost:5173`:
- Log in as a regular user → confirm model selector is hidden on initial load, then appears only if 2+ models load
- Log in as admin → confirm model selector always appears regardless of model count

---

## Task 2: Auto-select first model when `$models` store updates

**Files:**
- Modify: `src/lib/components/chat/Chat.svelte:150` (insert reactive statement after this line)

**Problem this solves:** When `initNewChat()` runs before models are fetched from the API, `availableModels` is empty and falls back to `selectedModels = ['']`. Once models load, without this reactive statement the user would still see "Select a model".

- [ ] **Step 1: Add the reactive statement**

In `src/lib/components/chat/Chat.svelte`, find lines 146–150:

```svelte
	$: if (atSelectedModel !== undefined) {
		selectedModelIds = [atSelectedModel.id];
	} else {
		selectedModelIds = selectedModels;
	}
```

Insert the following block **immediately after** line 150 (after the closing `}`):

```svelte
	// For non-admin users: when the models store changes, replace any empty/invalid
	// selected model with the first available model. This handles the case where
	// models load after initNewChat() already ran with an empty models list.
	$: if ($models.length > 0 && $user?.role !== 'admin') {
		const _available = $models
			.filter((m) => !(m?.info?.meta?.hidden ?? false))
			.map((m) => m.id);
		if (_available.length > 0) {
			const _fixed = selectedModels.map((id) => (id && _available.includes(id) ? id : _available[0]));
			if (_fixed.some((id, i) => id !== selectedModels[i])) {
				selectedModels = _fixed;
			}
		}
	}
```

**Why the change-guard?** Assigning `selectedModels = _fixed` when nothing changed would trigger downstream reactive statements (`saveSessionSelectedModels`, `savedModelIds`, `onSelectedModelIdsChange`) unnecessarily. The `_fixed.some(...)` check ensures we only assign when a real fix is needed.

**Prefix `_available` / `_fixed` with underscore** to avoid shadowing the `availableModels` local variable used in `initNewChat()`.

- [ ] **Step 2: Verify no reactive loop**

Check browser DevTools console after loading the chat page: there should be no rapid repeated calls to `saveSessionSelectedModels` or `console.log('initNewChat')`.

---

## Task 3: Guard against empty model in `loadChat()`

**Files:**
- Modify: `src/lib/components/chat/Chat.svelte:1367-1374` (in `loadChat()`)

**Problem this solves:** `loadChat()` sets `selectedModels` directly from the stored chat data (which may reference a model that no longer exists). Unlike `initNewChat()`, it has no fallback to first available model. For cloned chats where the original model is unavailable, this leaves `selectedModels` containing an invalid ID which the `ModelSelector.svelte` reactive statement at lines 42–50 clears to `''`.

- [ ] **Step 1: Add the non-admin guard in `loadChat()`**

In `src/lib/components/chat/Chat.svelte`, find lines 1367–1374 inside `loadChat()`:

```svelte
			selectedModels =
				(chatContent?.models ?? undefined) !== undefined
					? chatContent.models
					: [chatContent.models ?? ''];

			if (!($user?.role === 'admin' || ($user?.permissions?.chat?.multiple_models ?? true))) {
				selectedModels = selectedModels.length > 0 ? [selectedModels[0]] : [''];
			}
```

Replace with:

```svelte
			selectedModels =
				(chatContent?.models ?? undefined) !== undefined
					? chatContent.models
					: [chatContent.models ?? ''];

			if (!($user?.role === 'admin' || ($user?.permissions?.chat?.multiple_models ?? true))) {
				selectedModels = selectedModels.length > 0 ? [selectedModels[0]] : [''];
			}

			// For non-admin users: ensure no empty/invalid model after loading a chat.
			// Covers cloned chats where the original model may no longer be available.
			if ($user?.role !== 'admin') {
				const _loadAvailable = $models
					.filter((m) => !(m?.info?.meta?.hidden ?? false))
					.map((m) => m.id);
				if (_loadAvailable.length > 0) {
					selectedModels = selectedModels.map((id) =>
						id && _loadAvailable.includes(id) ? id : _loadAvailable[0]
					);
				}
			}
```

- [ ] **Step 2: Verify with a cloned chat scenario**

In the browser:
1. As a regular user, clone an existing chat (right-click menu on a sidebar item → Clone)
2. Navigate to the cloned chat
3. Confirm the model selector shows a valid model selected, not "Select a model" or an empty state
4. Confirm the cloned chat's original model is preserved if it is still available

---

## Task 4: Commit

- [ ] **Step 1: Stage and commit both files**

```bash
git add src/lib/components/chat/Navbar.svelte src/lib/components/chat/Chat.svelte
git commit -m "feat(model-selector): hide selector for users with ≤1 model, always auto-select for non-admins"
```

---

## Success Criteria

- [ ] Model selector is hidden during models-loading state for regular users
- [ ] With exactly 1 model, regular user sees no selector; that model is auto-selected silently
- [ ] With 2+ models, regular user sees the selector normally
- [ ] Admin always sees the full model selector regardless of model count
- [ ] After cloning a chat, regular user never sees "Select a model" placeholder
- [ ] If original model no longer exists, first available model is auto-selected for regular user
- [ ] No reactive loop (no console spam, no visible selector flicker)
- [ ] Share-page (`/s/:id`) continues to pass `showModelSelector={false}` and works as before
