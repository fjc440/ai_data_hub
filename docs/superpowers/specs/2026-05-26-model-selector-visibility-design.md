# Design: Model Selector Visibility & Auto-Selection

**Date:** 2026-05-26  
**Status:** Approved

---

## Problem

Current behavior for regular users:
- Model selector is always visible in Navbar, even before models load (shows "Select a model" placeholder)
- After cloning a chat whose original model is no longer available, `selectedModels` falls back to `['']` — an unselected/empty state
- No differentiation between admin and regular user behavior for model selection UX

## Goals

1. Regular users see the model selector **only when there are 2+ models** available. When there is 1 model, it is auto-selected silently; when models haven't loaded yet, nothing is shown.
2. Regular users are **never left in an unselected model state** — any empty selection is immediately resolved to the first available model.
3. Admins are **unaffected** — they always see the full model selector regardless of model count.

## Out of Scope

- Changing how admins manage or view models
- Changing model loading logic or the models API
- Changing the ModelSelector component's internal dropdown rendering

---

## Architecture

### Change 1 — `src/lib/components/layout/Navbar.svelte` (line ~115)

Wrap the `<ModelSelector>` render with a conditional:

```svelte
{#if $user?.role === 'admin' || $models.length > 1}
  <ModelSelector bind:selectedModels showSetDefault={!shareEnabled} />
{/if}
```

**State matrix for regular users:**

| `$models.length` | Selector visible | Model selected |
|---|---|---|
| 0 (loading) | No | — (nothing yet) |
| 1 | No | Auto-selected by Change 2/3 |
| 2+ | Yes | User chooses |

**Admin:** Always visible regardless of model count.

### Change 2 — `src/lib/components/chat/Chat.svelte` (new reactive statement)

Add a `$: models` reactive statement that runs whenever the `$models` store changes. For non-admin users, replaces any empty/invalid entry in `selectedModels` with the first available (non-hidden) model:

```js
$: if ($models.length > 0 && $user?.role !== 'admin') {
    const available = $models
        .filter(m => !m.info?.meta?.hidden)
        .map(m => m.id);
    if (available.length > 0) {
        const fixed = selectedModels.map(id =>
            id && available.includes(id) ? id : available[0]
        );
        // Only update if something changed to avoid infinite reactive loop
        if (fixed.some((id, i) => id !== selectedModels[i])) {
            selectedModels = fixed;
        }
    }
}
```

**Covers:** Initial page load (models arrive after component mounts), model list refresh via socket event.

### Change 3 — `src/lib/components/chat/Chat.svelte → loadChat()` (end of model selection block)

After the existing model selection fallback chain (URL params → folder → sessionStorage → settings → defaultModels → first available → `['']`), add a guard for non-admin users:

```js
// After all existing fallback logic...
if ($user?.role !== 'admin' && availableModels.length > 0) {
    selectedModels = selectedModels.map(id =>
        id && availableModels.find(m => m.id === id) ? id : availableModels[0].id
    );
}
```

**Covers:** New chats, cloned chats, direct navigation to `/c/:id` when original model is unavailable.

---

## Data Flow

```
models store updates ($models.length changes)
  → Change 1: Navbar re-evaluates ModelSelector visibility
  → Change 2: Chat.svelte reactive stmt runs, fixes empty selectedModels

loadChat() called (new/cloned/navigated chat)
  → existing fallback chain runs
  → Change 3: guard ensures no '' for non-admins
  → Change 2: reactive stmt runs on next tick as backup
```

---

## Key Files Modified

| File | Change |
|------|--------|
| `src/lib/components/layout/Navbar.svelte` | Conditional render of ModelSelector (1 line added) |
| `src/lib/components/chat/Chat.svelte` | New reactive stmt + guard in loadChat() (~15 lines) |

## Files NOT Modified

- `src/lib/components/chat/ModelSelector.svelte` — internal logic unchanged
- `src/lib/stores/index.ts` — models store unchanged
- `src/lib/apis/` — no API changes

---

## Success Criteria

- [ ] On fresh page load, model selector is hidden until models API responds
- [ ] With exactly 1 model, non-admin user sees no selector; model is auto-selected
- [ ] With 2+ models, non-admin user sees the selector normally
- [ ] Admin always sees the selector regardless of model count
- [ ] After cloning a chat, navigating to it never shows "Select a model" placeholder for non-admins
- [ ] If original model no longer exists, first available model is auto-selected for non-admins
- [ ] No reactive loop (selector flicker or infinite updates)
