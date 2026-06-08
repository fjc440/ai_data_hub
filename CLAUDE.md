# CLAUDE.md

> This file provides context for AI coding agents (Claude, Copilot, Cursor, etc.) working on this project.
> Read PROJECT.md for the full frontend architecture documentation.

---

## Project Summary

Open WebUI (v0.9.5) -- a full-stack AI chat application forked from [open-webui/open-webui](https://github.com/open-webui/open-webui). The frontend is a **SvelteKit SPA** (SSR disabled) with Tailwind CSS v4, communicating with a Python FastAPI backend.

We are modifying the **frontend UI and functionality** on top of the upstream project. Use **Superpower** to manage the overall workflow.

---

## Quick Reference

| What | Where |
|------|-------|
| All Svelte stores | `src/lib/stores/index.ts` |
| API client modules | `src/lib/apis/` (30 modules, uniform fetch pattern) |
| Shared UI components | `src/lib/components/common/` |
| Icon components | `src/lib/components/icons/` |
| Chat feature | `src/lib/components/chat/` |
| App layout/sidebar | `src/lib/components/layout/` |
| Routes | `src/routes/` (SvelteKit file-based) |
| Authenticated routes | `src/routes/(app)/` |
| Auth page | `src/routes/auth/+page.svelte` |
| Global styles | `src/app.css` + `src/tailwind.css` |
| Constants/URLs | `src/lib/constants.ts` |
| i18n locales | `src/lib/i18n/locales/` |
| Utility functions | `src/lib/utils/` |
| Superpower plans | `src/superpowers/` |

---

## Superpower Workflow

- All implementation plans and archives go in `src/superpowers/`.
- When working on a Superpower task, generate or update the plan in `src/superpowers/implementation-plan.md` first.
- Mark tasks as Done/In Progress/Pending in the plan as work progresses.

---

## Screenshots / Snapshots

- **All screenshots taken by `agent-browser` or any automated tool must be saved to `snapshots/`** at the project root.
- The `snapshots/` directory is listed in `.gitignore` and must never be committed.
- Do not store screenshots in `src/`, `public/`, or any other tracked directory.

---

## Working Style

- **Ask before scanning.** When the problem scope is unclear, ask the user ONE targeted question first. Do not run broad multi-file searches or read large components until you know exactly what you're looking for. The user knows the codebase; use them as the fastest lookup.
- State assumptions before making non-trivial changes. No silent assumptions — surface tradeoffs, ask before guessing, push back when a simpler approach exists.
- Keep changes small and scoped to the request. Minimum code that solves the problem. No speculative features, no abstractions for single-use code.
- Read the surrounding code before editing. Before adding code in a file, read the file's exports, the immediate caller, and any obvious shared utilities.
- For frontend work, default to a code-first workflow: inspect the relevant route, component, store, and CSS files before opening the browser.
- Do not blind-edit UI when the visual result matters. Make the code change first, then verify the result in the browser at meaningful checkpoints.
- Reuse an already-running local dev server on port `5173` when available. Start a separate dev server only when the existing one is unavailable, out of sync with the workspace, or isolation is required for debugging.
- Do not reopen the browser after every small edit. Batch related UI changes and verify them together unless the change is unusually risky.
- Match existing conventions even when another style looks cleaner. Conformance > taste.
- If existing patterns conflict, choose the newer or better-tested one and say why. Flag the other for cleanup — don't average or fork silently.
- Do not refactor adjacent code unless the task explicitly asks for it.
- If unsure, stop and ask instead of guessing.
- Define success criteria before starting a multi-step task. Loop until verified — don't prescribe steps, define what success looks like and iterate.
- Fail loud: if you can't be sure something worked, say so explicitly. "Migration completed" is wrong if records were skipped silently. "Tests pass" is wrong if any were skipped.
- Checkpoint after every significant step: summarize what was done, what's verified, what's left. If you lose track, stop and restate.

---

## Debugging Process

For runtime bugs, follow this sequence strictly — do NOT do broad code scans first:

1. **Hypothesize before looking.** From the symptom, state ONE specific hypothesis ("I think X isn't being called because Y"). Confirm with the user before reading code.
2. **Ask for the entry point.** The user knows the codebase better than a grep. Ask "which file/function handles X?" instead of searching.
3. **Minimum viable logs.** Add 1–2 `console.log` at the outermost entry of the suspect flow (e.g., "did this function even get called?"). Do NOT read the full call chain to understand context first.
4. **One log round → one conclusion.** Read the output, identify the exact failure point, fix only that. Do not pre-emptively fix adjacent issues.
5. **Never remove debug logs until the user says to.** The user may need to run multiple test scenarios.

---

## Verification

- Run the smallest relevant test first.
- If tests are skipped, say exactly which tests were skipped and why.
- Do not report success unless the requested behavior was verified.
- Prefer deterministic tools for formatting, linting, renaming, and validation.
- Tests verify intent, not just behavior. Every test must encode WHY the behavior matters, not just WHAT it does.
- `npm run check` / `svelte-check` can emit very large existing diagnostics. Do not paste full output into the agent context. Redirect output to a temp log, then report only the exit code, total error/warning summary, and diagnostics matching files changed in the current task.
- For targeted frontend validation, prefer commands like:
  `PATH=/Users/greygao/.nvm/versions/node/v22.22.2/bin:$PATH npm run check > /tmp/open-webui-check.log 2>&1; rg "path/to/changed/File.svelte" /tmp/open-webui-check.log`
- If the full check fails only because of known unrelated repository-wide diagnostics, state that explicitly and include the filtered result for touched files.

---

## Commit Conventions

- **Granularity by feature/phase**: merge one phase or one independent feature into 1–2 commits. Do not create a commit per sub-step.
- Scope commit messages: `feat(phase2): ...` / `fix(router): ...` / `chore: ...`.
- Only commit when the user explicitly asks. Do not rewrite already-pushed history on the default branch.

---

## Development Commands

```bash
npm run dev          # Dev server (Vite, port 5173)
npm run build        # Production build (static SPA -> build/)
npm run lint         # ESLint + svelte-check + pylint
npm run format       # Prettier (frontend) + ruff (backend)
npm run test:frontend  # Vitest unit tests
npm run cy:open      # Cypress E2E tests
```

Local frontend: `http://localhost:5173`
Test account: `gaoxy31@lenovo.com` / `123456`

---

## Code Conventions

### Svelte Components

- **Svelte 4 patterns** throughout: `export let` props, `createEventDispatcher()`, `$:` reactive statements.
- Svelte 5 is installed but runes are NOT adopted in existing code. Do NOT introduce `$state`, `$derived`, `$effect`, or `$props` unless explicitly asked.
- Component files use **PascalCase**: `MessageInput.svelte`, `ModelSelector.svelte`.
- Suffix conventions: `*Modal.svelte` (modals), `*Menu.svelte` (menus), `*Item.svelte` (list items).
- **No barrel exports** -- import components by direct file path:
  ```svelte
  import Modal from '$lib/components/common/Modal.svelte';
  ```
- i18n: Use `const i18n = getContext('i18n');` then `$i18n.t('key')`.

### Styling

- **Tailwind CSS v4** with `class` dark mode (`dark:` prefix).
- Custom gray palette defined in `src/tailwind.css` using OKLCH.
- Custom fonts: `.font-primary` (Archivo + Vazirmatn), `.font-secondary` (InstrumentSerif).
- Markdown rendering classes: `.markdown-prose`, `.markdown-prose-sm`.
- Avoid inline `style=` when a Tailwind class exists.
- Respect the `--app-text-scale` CSS variable for font sizing.

### State Management

- All global state lives in `src/lib/stores/index.ts` as flat `writable()` stores.
- No derived stores, no store libraries. Keep it simple.
- Pattern: call API function -> update store -> UI reacts.

### API Calls

- Every API function takes `token: string` as the first parameter.
- Token comes from `localStorage.token`.
- Follow the existing fetch + error pattern (see `src/lib/apis/` for examples).
- Errors extracted from `response.detail`.
- For streaming, use `EventSourceParserStream` via `src/lib/apis/streaming/`.

### TypeScript

- `strict: true` in tsconfig.
- Prefer explicit types; avoid `any` unless interfacing with untyped libs.
- Main types defined inline in stores and API files (not a central types dir).

### Formatting

- **Tabs** for indentation (not spaces).
- **Single quotes**.
- **No trailing commas**.
- **Print width**: 100 characters.
- **LF** line endings.
- Run `npm run format` before committing.

---

## Architecture Patterns to Follow

### Adding a New Page

1. Create route file under `src/routes/(app)/your-page/+page.svelte`
2. Import stores from `$lib/stores`
3. Import API functions from `$lib/apis/`
4. Use `getContext('i18n')` for translations
5. Follow existing layout patterns in sibling routes

### Adding a New API Module

1. Create file under `src/lib/apis/your-module/index.ts`
2. Import base URL from `$lib/constants`
3. Follow the exact fetch pattern used in other API modules
4. Token as first param, error handling with `let error = null`

### Adding a New Component

1. Place in the appropriate feature folder under `src/lib/components/`
2. Use `common/` for reusable primitives
3. Use `export let` for props
4. Use `createEventDispatcher()` or callback props for events
5. Follow PascalCase naming

### Adding a New Store

1. Add to `src/lib/stores/index.ts`
2. Use `writable()` with appropriate initial value
3. Export with a descriptive name

---

## Important Gotchas

- **SPA-only**: There is no server-side rendering. All data fetching happens client-side.
- **No centralized HTTP client**: Each API file uses raw `fetch`. No Axios, no interceptors.
- **Console logs stripped in prod**: `console.log`, `console.debug`, `console.error` are removed by esbuild in production builds. Use `console.warn` if you need prod-visible logging.
- **Pyodide scripts**: `npm run dev` and `npm run build` auto-fetch Pyodide WASM assets.
- **Large components**: `Chat.svelte` is 3,255 lines, `Sidebar.svelte` is 1,654 lines. Read carefully before editing.
- **Theme CSS**: Custom themes (Rose Pine) use `!important` overrides scoped to class selectors.
- **Auth guard**: Root `+layout.svelte` handles authentication redirect. Authenticated routes are under `(app)/`.
- **Socket.io**: Realtime events managed in root layout, referenced via `$socket` store.
- **Custom `.env`**: This fork points `PUBLIC_API_BASE_URL` to a custom backend and uses DeepSeek as the OpenAI provider.
- **Tailwind v4 arbitrary values**: `h-[24px]` style arbitrary values do NOT generate CSS in Tailwind v4 dev mode unless the value matches a known scale. Prefer scale utilities (`h-6`) or ensure the value is in the safelist.
- **`#sidebar-chat-item` ID rule**: `src/app.css` sets `padding-inline` and `min-height` on `#sidebar-chat-item`, overriding any Tailwind padding/height classes on that element.
- **npm build broken**: Pre-existing `@rollup/rollup-darwin-arm64` missing. Use `svelte-check` for type checking instead of a full build.
- **CodeBlock theme**: The outer container and header use `bg-[#f7f7f8] dark:bg-[#1e1e1e]` so the frame is light in day mode and dark in night mode. The code area (pre/hljs) is always dark from `github-dark.min.css`. Do not revert to always-dark.
- **CodeMirror focus styles**: `.cm-editor.cm-focused` outline and `.cm-activeLine` are overridden in `src/app.css` to remove the default blue highlight. Do not remove these overrides.
