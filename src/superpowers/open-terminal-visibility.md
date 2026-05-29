# Open Terminal Panel Visibility

## Goal

Keep the terminal/files panel hidden unless one of these two paths occurs:

1. The current conversation actively triggers a terminal `display_file` action and should open preview immediately.
2. The user explicitly clicks a `terminal-preview://...` file link in chat content.

## Non-Goals

- Selecting or enabling a terminal must not open the panel.
- Loading or switching chats must not replay old terminal previews.
- Historical terminal links in existing messages must not auto-open during chat restore.

## Touchpoints

- `src/lib/components/chat/Chat.svelte`
  - Keep `terminal:display_file` as the only automatic terminal preview entry.
  - Remove chat-restore auto-preview of the last terminal-linked file.
- `src/lib/components/chat/ChatControls.svelte`
  - Remove the reactive auto-open tied to terminal selection.
  - Keep the existing open-on-`showFileNavPath` behavior for explicit preview requests.
- `src/lib/components/chat/FileNav.svelte`
  - Remove pending preview handoff used only for chat restore timing.
- `src/lib/stores/index.ts`
  - Remove restore-only terminal preview store if no longer needed.
- `src/lib/components/chat/Messages/Markdown/MarkdownInlineTokens.svelte`
  - Keep click-to-preview behavior unchanged.

## Success Criteria

- Terminal panel stays hidden on initial load, chat switch, and terminal selection.
- `terminal:display_file` still opens the panel and previews the target file during the active conversation.
- Clicking a file preview link in chat still opens the panel and previews the target file.
