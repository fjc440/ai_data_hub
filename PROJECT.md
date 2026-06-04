# Open WebUI - Frontend Project Documentation

> Based on [open-webui/open-webui](https://github.com/open-webui/open-webui) v0.9.5

---

## 1. Tech Stack Overview

| Layer | Technology | Version |
|-------|-----------|---------|
| Framework | SvelteKit (SPA, SSR disabled) | 2.x |
| UI Library | Svelte | 5.x |
| Build Tool | Vite | 5.x |
| Styling | Tailwind CSS (v4) + PostCSS | 4.x |
| Language | TypeScript (strict mode) | 5.5 |
| Package Manager | npm | >=6.0.0 |
| Node | Node.js | 22.x (use `nvm use 22`; local verified path: `/Users/greygao/.nvm/versions/node/v22.22.2/bin/node`) |
| Linting | ESLint + Prettier | - |
| Testing | Vitest (unit) + Cypress (E2E) | - |
| i18n | i18next + browser language detector | - |
| Realtime | socket.io-client | - |
| Rich Text | TipTap + ProseMirror | - |
| Code Editor | CodeMirror | - |
| Markdown | marked + DOMPurify | - |

### Key Runtime Dependencies

- **Pyodide** -- in-browser Python execution via Web Worker
- **Hugging Face Transformers (WASM)** -- in-browser ML inference
- **ONNX Runtime (WASM)** -- model execution in browser
- **KaTeX** -- math rendering
- **Mermaid** -- diagram rendering
- **Chart.js** -- chart rendering
- **xterm.js** -- terminal emulator
- **Yjs** -- collaborative editing (CRDT)
- **pdfjs-dist** -- PDF viewing
- **Shiki / highlight.js** -- syntax highlighting
- **bits-ui / paneforge** -- headless UI primitives
- **@xyflow/svelte** -- node graph editor
- **Fuse.js** -- fuzzy search
- **MSAL** -- Azure OAuth
- **Leaflet** -- maps

---

## 2. Project Structure

```
open-webui/
├── src/                          # Frontend source code
│   ├── app.html                  # SvelteKit HTML shell (splash screen, theme bootstrap)
│   ├── app.css                   # Global styles (fonts, prose, scrollbars, editor styles)
│   ├── tailwind.css              # Tailwind v4 entry (OKLCH gray palette, base overrides)
│   ├── app.d.ts                  # TypeScript ambient declarations
│   │
│   ├── routes/                   # SvelteKit file-based routing (SPA)
│   │   ├── +layout.js            # Root config: ssr=false (pure SPA)
│   │   ├── +layout.svelte        # Root layout: socket.io, auth guard, i18n, Pyodide worker
│   │   ├── +error.svelte         # Global error page
│   │   ├── auth/                 # /auth -- login/signup
│   │   ├── error/                # /error -- backend-not-found
│   │   ├── s/[id]/               # /s/:id -- shared chat (public link)
│   │   ├── watch/                # /watch -- viewer
│   │   └── (app)/                # Route group: authenticated pages with sidebar
│   │       ├── +layout.svelte    # App shell: sidebar, settings modal, model loading
│   │       ├── +page.svelte      # / -- main chat interface
│   │       ├── c/[id]/           # /c/:id -- individual chat
│   │       ├── home/             # /home -- dashboard
│   │       ├── channels/[id]/    # /channels/:id -- channel messaging
│   │       ├── notes/            # /notes -- notes (list, new, [id])
│   │       ├── calendar/         # /calendar
│   │       ├── automations/      # /automations (list, [id])
│   │       ├── playground/       # /playground (chat, completions, images)
│   │       ├── workspace/        # /workspace (models, prompts, tools, skills, functions, knowledge)
│   │       └── admin/            # /admin (settings, users, functions, evaluations, analytics)
│   │
│   └── lib/                      # Shared library ($lib alias)
│       ├── constants.ts          # API URLs, version, file types, defaults
│       ├── constants/permissions.ts  # Permission definitions
│       ├── shortcuts.ts          # Keyboard shortcut config
│       │
│       ├── stores/index.ts       # ALL Svelte stores (~60 writable stores, single file)
│       ├── types/index.ts        # Shared TypeScript types (minimal)
│       │
│       ├── apis/                 # Backend API client (30 modules)
│       │   ├── index.ts          # Core: getModels, chatCompleted, task generation
│       │   ├── auths/            # Auth endpoints
│       │   ├── chats/            # Chat CRUD
│       │   ├── models/           # Model management
│       │   ├── streaming/        # SSE streaming parser
│       │   ├── ollama/           # Ollama API
│       │   ├── openai/           # OpenAI-compatible API
│       │   ├── audio/            # TTS/STT
│       │   ├── images/           # Image generation
│       │   ├── retrieval/        # RAG retrieval
│       │   ├── knowledge/        # Knowledge base
│       │   ├── files/            # File upload
│       │   ├── users/            # User management
│       │   ├── tools/            # Tools
│       │   ├── functions/        # Functions
│       │   ├── channels/         # Channels
│       │   ├── notes/            # Notes
│       │   └── ...               # (+ folders, groups, configs, memories, etc.)
│       │
│       ├── components/           # UI components (~530 .svelte files)
│       │   ├── common/           # Reusable primitives (Modal, Dropdown, Switch, etc.)
│       │   ├── icons/            # SVG icon components (178 files)
│       │   ├── chat/             # Chat feature (125 files, largest module)
│       │   ├── layout/           # App shell (Sidebar, Navbar, modals)
│       │   ├── admin/            # Admin panel
│       │   ├── workspace/        # Workspace management
│       │   ├── channel/          # Channel messaging
│       │   ├── notes/            # Notes editor
│       │   ├── playground/       # Playground
│       │   ├── calendar/         # Calendar
│       │   ├── automations/      # Automations
│       │   └── *.svelte          # Root-level modals (AddConnectionModal, etc.)
│       │
│       ├── utils/                # Utility functions
│       │   ├── index.ts          # General utils (2000+ lines)
│       │   ├── marked/           # Custom marked.js extensions (KaTeX, citations, etc.)
│       │   ├── transitions/      # Svelte transition animations
│       │   ├── audio.ts          # Audio processing
│       │   ├── connections.ts    # Connection handling
│       │   └── ...               # (code highlight, CSP, file conversion, etc.)
│       │
│       ├── i18n/                 # Internationalization
│       │   ├── index.ts          # i18next config + Svelte store wrapper
│       │   └── locales/          # 62 language JSON files
│       │
│       ├── workers/              # Web Workers
│       │   ├── pyodide.worker.ts # In-browser Python execution
│       │   └── kokoro.worker.ts  # Kokoro TTS engine
│       │
│       └── pyodide/              # Pyodide kernel management
│
├── static/                       # Static assets
│   ├── assets/fonts/             # Custom fonts (Inter, Archivo, Mona Sans, etc.)
│   ├── assets/images/            # Background images
│   ├── assets/emojis/            # SVG emoji set (Twemoji)
│   ├── audio/                    # Sound effects
│   ├── themes/                   # Community theme CSS (Rose Pine variants)
│   ├── pyodide/                  # Pyodide WASM runtime
│   ├── sql.js/                   # SQLite WASM
│   └── static/                   # PWA icons, favicons, manifest, custom.css
│
├── backend/                      # Python FastAPI backend (not covered here)
├── cypress/                      # E2E tests
├── test/                         # Unit tests
│
├── package.json                  # Dependencies & scripts
├── svelte.config.js              # SvelteKit: adapter-static (SPA), vitePreprocess
├── vite.config.ts                # Vite: sveltekit plugin, ONNX WASM copy, prod console strip
├── tailwind.config.js            # Tailwind: dark mode (class), typography plugin
├── postcss.config.js             # PostCSS: @tailwindcss/postcss
├── tsconfig.json                 # TypeScript: strict, SvelteKit paths
├── .eslintrc.cjs                 # ESLint: recommended + TS + Svelte + Cypress
├── .prettierrc                   # Prettier: tabs, single quotes, no trailing commas, 100 width
├── Dockerfile                    # Multi-stage: Node (frontend) + Python (backend)
└── docker-compose.yaml           # Ollama + Open WebUI services
```

---

## 3. Architecture Patterns

### 3.1 Routing

SvelteKit file-based routing with **SSR disabled** (`ssr = false` in `+layout.js`), making this a pure SPA built with `@sveltejs/adapter-static`.

- **Route groups**: `(app)/` groups all authenticated pages under a shared layout with sidebar
- **Dynamic routes**: `[id]` params for chats, channels, notes, etc.
- **Layouts**: Nested layouts provide auth guards, sidebar, and feature-specific chrome

### 3.2 State Management

**Flat global Svelte stores** -- all state in a single `src/lib/stores/index.ts` file (~60 `writable` stores). No derived stores, no store-to-store subscriptions, no state management library.

Key stores:
| Store | Type | Purpose |
|-------|------|---------|
| `user` | `SessionUser` | Current authenticated user |
| `config` | `Config` | Backend feature flags, OAuth, UI config |
| `settings` | `Settings` | User preferences (60+ fields) |
| `models` | `Model[]` | Available AI models |
| `chats` | `Chat[]` | Chat list |
| `chatId` | `string` | Current active chat |
| `socket` | `Socket` | socket.io connection |
| `theme` | `string` | Current theme (system/dark/light/custom) |
| `mobile` | `boolean` | Mobile viewport detection |
| `showSidebar` | `boolean` | Sidebar visibility |
| `showSettings` | `boolean` | Settings modal visibility |

**Data flow**: `Component -> API function(token) -> JSON response -> store.set() -> Svelte reactivity`

### 3.3 API Layer

30 API client modules in `src/lib/apis/`, each following an identical pattern:

```typescript
export const doSomething = async (token: string, ...params) => {
    let error = null;
    const res = await fetch(`${BASE_URL}/endpoint`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            ...(token && { authorization: `Bearer ${token}` })
        },
        body: JSON.stringify(payload)
    })
    .then(async (res) => { if (!res.ok) throw await res.json(); return res.json(); })
    .catch((err) => { error = err.detail ?? err; return null; });
    if (error) throw error;
    return res;
};
```

- **Auth**: Bearer token from `localStorage.token`, passed as first arg to every function
- **Error handling**: Uniform `let error = null` / `throw error` pattern; errors from `response.detail`
- **Streaming**: SSE via `EventSourceParserStream` in `apis/streaming/`
- **No centralized HTTP client** -- each function uses raw `fetch`

### 3.4 Component Architecture

**Feature-folder** organization:
- Each feature gets a top-level `.svelte` entry point + same-named subfolder for children
- `common/` = shared design system (Modal, Dropdown, Switch, Tooltip, etc.)
- `icons/` = flat SVG icon library (178 components)
- **No barrel exports** -- all imports use direct file paths

**Component patterns** (Svelte 4 style):
- Props: `export let propName`
- Events: `createEventDispatcher()` and callback props coexist
- Context: `getContext('i18n')` for translations
- Reactivity: `$:` reactive statements

### 3.5 Styling

- **Tailwind CSS v4** with `class` dark mode strategy
- **OKLCH color palette** for custom grays (gray-50 to gray-950)
- **Custom fonts**: Inter (primary variable), Archivo, Mona Sans, InstrumentSerif (serif), Vazirmatn (Arabic)
- **UI scaling**: CSS variable `--app-text-scale` controls global font size
- **Theme system**: Light/dark/system + community CSS themes (Rose Pine)
- **Custom scrollbars**, shimmer animations, and editor-specific styles in `app.css`

### 3.6 i18n

- **62 languages** supported via i18next
- Lazy-loaded locale JSON files under `src/lib/i18n/locales/`
- Detection: querystring > localStorage > browser
- Svelte store wrapper for reactivity
- ~2,320 translation keys using fallback-to-key pattern

---

## 4. Key Files Reference

| Purpose | File |
|---------|------|
| App entry HTML | `src/app.html` |
| Root layout | `src/routes/+layout.svelte` |
| Auth page | `src/routes/auth/+page.svelte` |
| Main chat | `src/routes/(app)/+page.svelte` |
| App layout (sidebar) | `src/routes/(app)/+layout.svelte` |
| All stores | `src/lib/stores/index.ts` |
| API base URLs | `src/lib/constants.ts` |
| Permissions | `src/lib/constants/permissions.ts` |
| Chat component | `src/lib/components/chat/Chat.svelte` |
| Sidebar | `src/lib/components/layout/Sidebar.svelte` |
| Settings modals | `src/lib/components/chat/Settings/` |
| Admin settings | `src/lib/components/admin/Settings/` |
| Common UI | `src/lib/components/common/` |
| Global styles | `src/app.css` + `src/tailwind.css` |
| i18n config | `src/lib/i18n/index.ts` |

---

## 5. Development Commands

```bash
# Install dependencies
npm install

# Development server (hot reload, port 5173 by default)
npm run dev

# Build for production (static SPA to build/)
npm run build

# Lint (ESLint + svelte-check + pylint)
npm run lint

# Format (Prettier for frontend, ruff for backend)
npm run format

# Unit tests
npm run test:frontend

# E2E tests
npm run cy:open

# Parse i18n keys
npm run i18n:parse
```

---

## 6. Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `PUBLIC_API_BASE_URL` | (empty, uses same origin) | Backend API URL override |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OPENAI_API_BASE_URL` | (empty) | OpenAI-compatible API URL |
| `OPENAI_API_KEY` | (empty) | OpenAI API key |
| `CORS_ALLOW_ORIGIN` | `*` | CORS configuration |

---

## 7. Build & Deployment

- **SPA build**: `adapter-static` outputs to `build/` with `index.html` fallback
- **Docker**: Multi-stage build -- Node 22 Alpine for frontend, Python 3.11 for backend
- **Port**: Backend serves on 8080, frontend is embedded as static files
- **Version**: Git commit hash or package.json version, polled every 60s
- **Production optimizations**: Console logs stripped via esbuild, source maps enabled

---

## 8. Customization Decisions (Fork-Specific)

### UI / Design

- **Branding**: `$WEBUI_NAME` is overridden by backend config. "AI Data Hub" is hardcoded in visible UI places (sidebar logo, login page) because the backend override is unreliable in this deployment.
- **CodeBlock theme**: Light frame in day mode (`bg-[#f7f7f8]`), dark in night mode (`dark:bg-[#1e1e1e]`). The code area (pre/hljs) always uses `github-dark.min.css` for syntax highlighting. Do **not** revert to an always-dark frame.
- **CodeMirror overrides** (`src/app.css`): `.cm-editor.cm-focused { outline: none }` and `.cm-activeLine` background are neutralised to prevent the default blue focus ring and active-line highlight.
- **max-w-[768px]** message width: do not change.
- **`--app-text-scale`**: CSS variable that scales all paddings in `#sidebar-chat-item`. Always use `calc(Xpx * var(--app-text-scale, 1))` for any new hard-coded pixel values on that element.

### i18n

- Locale list trimmed to `en-US` and `zh-CN` only (see `src/lib/i18n/locales/languages.json`).
- Translation infrastructure (i18next) is kept intact; only the language list is pruned.

### Settings

- Non-admin users see only `General` and `Account` tabs in the Settings modal (enforced in `SettingsModal.svelte`).

### Sidebar

- RECENTS section header uses `nonInteractive={true}` on the `<Folder>` component so it renders as a plain `<div>` label (no hover, no collapse).
- Chat item hover gradient colors match the item background exactly: `from-[#f0f0f0]` on hover, `from-[#e5e5e5]` on active/selected.

### Snapshots

- All screenshots taken by `agent-browser` or any automated tool must be saved to `snapshots/` at the project root.
- `snapshots/` is in `.gitignore` and must never be committed.
