# Superpower Implementation Plan

> AI Data Hub frontend customization based on upstream Open WebUI v0.9.5

---

## Phase 1: Foundation

| #   | Task                                  | Status | Files                           |
| --- | ------------------------------------- | ------ | ------------------------------- |
| 1.1 | Font swap: `.font-primary` to Inter   | Done   | `src/app.css`                   |
| 1.2 | Color tokens: `--color-lenovo*`       | Done   | `src/tailwind.css`              |
| 1.3 | Logo asset: `lenovo-logo.png`         | Done   | `static/static/lenovo-logo.png` |
| 1.4 | Animation: `fadeInInterface` keyframe | Done   | `src/app.css`                   |

## Phase 2: Login Page

| #   | Task                                             | Status | Files                                                  |
| --- | ------------------------------------------------ | ------ | ------------------------------------------------------ |
| 2.1 | Two-tab layout (IT Code / Account)               | Done   | `src/routes/auth/+page.svelte`                         |
| 2.2 | IT Code tab disabled with hint                   | Done   | `src/routes/auth/+page.svelte`                         |
| 2.3 | Lenovo logo + brand header                       | Done   | `src/routes/auth/+page.svelte`                         |
| 2.4 | Input field styling (#fafafa bg, #e5e5e5 border) | Done   | `src/routes/auth/+page.svelte`                         |
| 2.5 | OAuth provider buttons                           | Done   | `src/routes/auth/+page.svelte`                         |
| 2.6 | Tab height jump fix + password icon alignment    | Done   | `src/routes/auth/+page.svelte`, `SensitiveInput` props |

## Phase 3: Sidebar

| #    | Task                                                   | Status | Files                               |
| ---- | ------------------------------------------------------ | ------ | ----------------------------------- |
| 3.1  | Background #f9f9f9 (both collapsed + expanded)         | Done   | `Sidebar.svelte`                    |
| 3.2  | Lenovo logo header (36px)                              | Done   | `Sidebar.svelte`                    |
| 3.3  | New Chat button bg-[#f0f0f0]                           | Done   | `Sidebar.svelte`                    |
| 3.4  | Hover/active colors (#f0f0f0/#e5e5e5)                  | Done   | `Sidebar.svelte`, `ChatItem.svelte` |
| 3.5  | Footer border-t #e5e5e5                                | Done   | `Sidebar.svelte`                    |
| 3.6  | Gradient updates                                       | Done   | `Sidebar.svelte`                    |
| 3.7  | Chat item: text-[13px], text-[#676767], py-[7px], px-3 | Done   | `ChatItem.svelte`                   |
| 3.8  | Remove time display from chat items                    | Done   | `ChatItem.svelte`                   |
| 3.9  | Remove time grouping (Today/Yesterday/etc.)            | Done   | `Sidebar.svelte`                    |
| 3.10 | Footer avatar: black circle with initial               | Done   | `Sidebar.svelte`                    |
| 3.11 | Button text sizes to text-[13px]                       | Done   | `Sidebar.svelte`                    |

## Phase 4: Main Page

| #   | Task                                                    | Status | Files                                       |
| --- | ------------------------------------------------------- | ------ | ------------------------------------------- |
| 4.1 | Rotating slogan (4 scenarios, bilingual)                | Done   | `Placeholder.svelte`                        |
| 4.2 | Suggestion cards removed                                | Done   | `Placeholder.svelte`                        |
| 4.3 | Follow-up questions default off                         | Done   | `Chat.svelte:2456`                          |
| 4.4 | Greeting + input bar alignment (max-w-768px, spacing)   | Done   | `Placeholder.svelte`, `MessageInput.svelte` |
| 4.5 | Composer border/shadow: border-[#e5e5e5], subtle shadow | Done   | `MessageInput.svelte`                       |

## Phase 5: Chat Interface

| #   | Task                                           | Status | Files                                   |
| --- | ---------------------------------------------- | ------ | --------------------------------------- |
| 5.1 | User message bubble: bg-[#f0f0f0], px-5 py-2.5 | Done   | `UserMessage.svelte`                    |
| 5.2 | Message text: text-[15px] leading-[1.65]       | Done   | `src/app.css` (.markdown-prose)         |
| 5.3 | Code block font: text-[13px] leading-[1.7]     | Done   | `CodeBlock.svelte`                      |
| 5.4 | Message stream width: max-w-[768px]            | Done   | `Message.svelte`, `MessageInput.svelte` |
| 5.5 | Composer max-width: 768px                      | Done   | `MessageInput.svelte`                   |

## Phase 6: Navigation & Search

| #   | Task                                    | Status | Files                |
| --- | --------------------------------------- | ------ | -------------------- |
| 6.1 | Navbar hover colors: hover:bg-[#f0f0f0] | Done   | `Navbar.svelte`      |
| 6.2 | Search modal: hover/selected #f0f0f0    | Done   | `SearchModal.svelte` |
| 6.3 | Hide top-right user menu                | Done   | `Navbar.svelte`      |
| 6.4 | Add share button in chat detail navbar  | Done   | `Navbar.svelte`      |

## Phase 7: Branding

| #   | Task                                    | Status | Files                       |
| --- | --------------------------------------- | ------ | --------------------------- |
| 7.1 | APP_NAME: 'Open WebUI' -> 'AI Data Hub' | Done   | `src/lib/constants.ts`      |
| 7.2 | Notification titles use $WEBUI_NAME     | Done   | `src/routes/+layout.svelte` |
| 7.3 | Channel titles use $WEBUI_NAME          | Done   | `Channel.svelte`            |

## Phase 8: Animations & Polish

| #   | Task                             | Status | Files                |
| --- | -------------------------------- | ------ | -------------------- |
| 8.1 | fade-in-interface on Placeholder | Done   | `Placeholder.svelte` |
| 8.2 | fade-in-interface on SearchModal | Done   | `SearchModal.svelte` |

## Phase 9: UI Stability Alignment

| #   | Task                                                                                           | Status | Files                                                                                                             |
| --- | ---------------------------------------------------------------------------------------------- | ------ | ----------------------------------------------------------------------------------------------------------------- |
| 9.1 | Search modal: fixed panel height + prototype-aligned preview surface                           | Done   | `src/lib/components/layout/SearchModal.svelte`                                                                    |
| 9.2 | Thinking block: reduce expand/collapse jump for reasoning details                              | Done   | `src/lib/components/common/Collapsible.svelte`, `src/lib/components/chat/Messages/Markdown/MarkdownTokens.svelte` |
| 9.3 | Chat detail: add extra top offset so first message actions clear sticky navbar                 | Done   | `src/lib/components/chat/Messages.svelte`                                                                         |
| 9.4 | Settings account avatar: keep default avatar aligned with sidebar footer styling in light mode | Done   | `src/lib/components/chat/Settings/Account/UserProfileImage.svelte`                                                |
| 9.5 | Response footer: remove info icon, align icon colors, add slightly more vertical spacing       | Done   | `src/lib/components/chat/Messages/ResponseMessage.svelte`                                                         |

## Phase 10: Feedback Entry & Modal

| #    | Task                                                           | Status | Files                                                                                                         |
| ---- | -------------------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------- |
| 10.1 | Add sidebar user-menu `Feedback` entry                         | Done   | `src/lib/components/layout/Sidebar/UserMenu.svelte`                                                           |
| 10.2 | Add standalone feedback modal aligned with shared modal styles | Done   | `src/lib/components/layout/Sidebar/FeedbackModal.svelte`, `src/lib/components/common/Modal.svelte`            |
| 10.3 | Wire frontend feedback submission API                          | Done   | `src/lib/apis/evaluations/index.ts`, `src/lib/components/layout/Sidebar/FeedbackModal.svelte`                 |
| 10.4 | Validate modal behavior and backend submission                 | Done   | `src/lib/components/layout/Sidebar/UserMenu.svelte`, `src/lib/components/layout/Sidebar/FeedbackModal.svelte` |

## Phase 11: Ubuntu Build Failure Incident Response

| #    | Task                                                                  | Status      | Files                                             |
| ---- | --------------------------------------------------------------------- | ----------- | ------------------------------------------------- |
| 11.1 | Document the EPIPE investigation, evidence, root cause, and timeline  | Done        | `src/superpowers/security-incident-2026-06-22.md` |
| 11.2 | Preserve malicious persistence and executable artifacts on the host   | Done        | Server quarantine directory                       |
| 11.3 | Disable malicious cron persistence and stop the associated process    | Done        | `/etc/cron.d/apt-compat`, running processes       |
| 11.4 | Verify persistence does not return and full build succeeds            | Done        | Server runtime                                    |

## Phase 12: Open Terminal Single-Container Hardening

| #    | Task                                                               | Status      | Files                                                   |
| ---- | ------------------------------------------------------------------ | ----------- | ------------------------------------------------------- |
| 12.1 | Review failure modes and define layered session-reclamation design | Done   | `src/superpowers/open-terminal-single-container-hardening.md` |
| 12.2 | Document deployment gates, monitoring, rollback, and verification  | Done   | `src/superpowers/open-terminal-single-container-hardening.md` |

---

## Skipped (by decision)

- VisionGate splash screen
- AI Avatar component
- Composer bottom bar simplification (integration toggles already conditional)

## Key Decisions

- **Inter font globally**: Switched from Archivo to Inter
- **Sidebar features preserved**: Only visual restyle, all features kept
- **Dark mode kept**: All new styles include `dark:` variants
- **i18n**: Inline bilingual `{ en, zh }` objects for new text, NOT translation JSON files
- **Border radius**: Component-level per demo (not global token)
- **Follow-ups default off**: Changed default; users can re-enable in settings
