<script lang="ts">
	import DOMPurify from 'dompurify';
	import { decode } from 'html-entities';
	import { toast } from 'svelte-sonner';

	import type { Token } from 'marked';
	import { getContext } from 'svelte';
	import { goto } from '$app/navigation';

	const i18n = getContext('i18n');

	import { WEBUI_BASE_URL } from '$lib/constants';
	import { copyToClipboard, unescapeHtml } from '$lib/utils';
	import { showFileNavPath, showControls } from '$lib/stores';

	import Image from '$lib/components/common/Image.svelte';
	import KatexRenderer from './KatexRenderer.svelte';
	import Source from './Source.svelte';
	import HtmlToken from './HTMLToken.svelte';
	import TextToken from './MarkdownInlineTokens/TextToken.svelte';
	import CodespanToken from './MarkdownInlineTokens/CodespanToken.svelte';
	import MentionToken from './MarkdownInlineTokens/MentionToken.svelte';
	import NoteLinkToken from './MarkdownInlineTokens/NoteLinkToken.svelte';
	import SourceToken from './SourceToken.svelte';

	export let id: string;
	export let done = true;
	export let tokens: Token[];
	export let sourceIds = [];
	export let onSourceClick: Function = () => {};
	export let onMenuSelect: Function = () => {};

	/**
	 * Check if a URL is a same-origin note link and return the note ID if so.
	 */
	const getNoteIdFromHref = (href: string): string | null => {
		try {
			const url = new URL(href, window.location.origin);
			if (url.origin === window.location.origin) {
				const match = url.pathname.match(/^\/notes\/([^/]+)$/);
				if (match) {
					return match[1];
				}
			}
		} catch {
			// Invalid URL
		}
		return null;
	};

	/**
	 * Handle link clicks - intercept same-origin app URLs for in-app navigation
	 */
	const getQuickQuestionTitle = (token: Token) => {
		const linkToken = token as any;
		const raw = String(linkToken?.raw ?? '');
		const match = raw.match(/^\[([\s\S]+)\]\([^)]+\)$/);
		return (match?.[1] || String(linkToken?.text ?? '')).trim();
	};

	const isQuickActionHref = (href: string) =>
		href.startsWith('quick-question://') || href === '#quick-question' || href === '#quickstart';

	const getQuickActionFallback = (href: string, title: string) => {
		if (!title) return '';
		return href === '#quickstart' ? title : `Please introduce ${title}`;
	};

	const handleLinkClick = (e: MouseEvent, href: string, token?: Token) => {
		if (isQuickActionHref(href)) {
			e.preventDefault();
			const title = token ? getQuickQuestionTitle(token) : '';
			const prompt = decode(
				String((token as any)?.title ?? '').trim() || getQuickActionFallback(href, title)
			);
			if (prompt) {
				onMenuSelect(prompt);
			}
			return;
		}

		// Terminal file preview links — open in FileNav right panel
		if (href.startsWith('terminal-preview://')) {
			e.preventDefault();
			const path = href.slice('terminal-preview://'.length);
			showControls.set(true);
			showFileNavPath.set(path);
			// Retry after 200ms: FileNav may not be mounted yet when the first
			// emission fires (panel just opened), so the store value gets consumed
			// before the subscription handler can act on it. The second emission
			// lands once the component is fully mounted and ready.
			setTimeout(() => {
				showFileNavPath.set(path);
			}, 300);
			return;
		}
		try {
			const url = new URL(href, window.location.origin);
			// Check if same origin and an in-app route
			if (
				url.origin === window.location.origin &&
				(url.pathname.startsWith('/notes/') ||
					url.pathname.startsWith('/c/') ||
					url.pathname.startsWith('/channels/'))
			) {
				e.preventDefault();
				goto(url.pathname + url.search + url.hash);
			}
		} catch {
			// Invalid URL, let browser handle it
		}
	};
</script>

{#each tokens as token, tokenIdx (tokenIdx)}
	{#if token.type === 'escape'}
		{unescapeHtml(token.text)}
	{:else if token.type === 'html'}
		<HtmlToken {id} {token} {onSourceClick} />
	{:else if token.type === 'link'}
		{@const noteId = getNoteIdFromHref(token.href)}
		{#if noteId}
			<NoteLinkToken {noteId} href={token.href} />
		{:else if token.tokens}
			<a
				href={token.href}
				target="_blank"
				rel="nofollow"
				title={isQuickActionHref(token.href) ? undefined : token.title}
				class={token.href.startsWith('terminal-preview://')
					? 'italic !text-blue-900 dark:!text-blue-300'
					: isQuickActionHref(token.href)
						? 'quick-question-link'
						: ''}
				on:click={(e) => handleLinkClick(e, token.href, token)}
			>
				<svelte:self id={`${id}-a`} tokens={token.tokens} {onSourceClick} {onMenuSelect} {done} />
			</a>
		{:else}
			<a
				href={token.href}
				target="_blank"
				rel="nofollow"
				title={isQuickActionHref(token.href) ? undefined : token.title}
				class={token.href.startsWith('terminal-preview://')
					? 'italic !text-blue-900 dark:!text-blue-300'
					: isQuickActionHref(token.href)
						? 'quick-question-link'
						: ''}
				on:click={(e) => handleLinkClick(e, token.href, token)}>{token.text}</a
			>
		{/if}
	{:else if token.type === 'image'}
		<Image src={token.href} alt={token.text} />
	{:else if token.type === 'strong'}
		<strong><svelte:self id={`${id}-strong`} tokens={token.tokens} {onSourceClick} {onMenuSelect} /></strong>
	{:else if token.type === 'em'}
		<em><svelte:self id={`${id}-em`} tokens={token.tokens} {onSourceClick} {onMenuSelect} /></em>
	{:else if token.type === 'codespan'}
		<CodespanToken {token} {done} />
	{:else if token.type === 'br'}
		<br />
	{:else if token.type === 'del'}
		<del><svelte:self id={`${id}-del`} tokens={token.tokens} {onSourceClick} {onMenuSelect} /></del>
	{:else if token.type === 'inlineKatex'}
		{#if token.text}
			<KatexRenderer content={token.text} displayMode={token?.displayMode ?? false} />
		{/if}
	{:else if token.type === 'iframe'}
		<iframe
			src="{WEBUI_BASE_URL}/api/v1/files/{token.fileId}/content"
			title={token.fileId}
			width="100%"
			frameborder="0"
			on:load={(e) => {
				try {
					e.currentTarget.style.height =
						e.currentTarget.contentWindow.document.body.scrollHeight + 20 + 'px';
				} catch {}
			}}
		></iframe>
	{:else if token.type === 'mention'}
		<MentionToken {token} />
	{:else if token.type === 'footnote'}
		{@html DOMPurify.sanitize(
			`<sup class="footnote-ref footnote-ref-text">${token.escapedText}</sup>`
		) || ''}
	{:else if token.type === 'citation'}
		{#if (sourceIds ?? []).length > 0}
			<SourceToken {id} {token} {sourceIds} onClick={onSourceClick} />
		{:else}
			<TextToken {token} {done} />
		{/if}
	{:else if token.type === 'text'}
		<TextToken {token} {done} />
	{/if}
{/each}

<style>
	.quick-question-link,
	:global(.markdown-prose a.quick-question-link),
	:global(.markdown-prose a[href='#quickstart']),
	:global(.markdown-prose a[href='#quick-question']) {
		color: #111827 !important;
		cursor: pointer !important;
		font-weight: 500 !important;
		text-decoration: underline dashed #9ca3af !important;
		text-decoration-line: underline !important;
		text-decoration-style: dashed !important;
		text-decoration-color: #9ca3af !important;
		text-underline-offset: 3px !important;
		transition:
			color 160ms ease,
			text-decoration-color 160ms ease;
	}

	.quick-question-link:hover,
	:global(.markdown-prose a.quick-question-link:hover),
	:global(.markdown-prose a[href='#quickstart']:hover),
	:global(.markdown-prose a[href='#quick-question']:hover) {
		color: #4b5563 !important;
		text-decoration: underline dashed #6b7280 !important;
		text-decoration-color: #6b7280 !important;
	}

	:global(.dark) .quick-question-link,
	:global(.dark .markdown-prose a.quick-question-link),
	:global(.dark .markdown-prose a[href='#quickstart']),
	:global(.dark .markdown-prose a[href='#quick-question']) {
		color: #f3f4f6 !important;
		text-decoration: underline dashed #9ca3af !important;
		text-decoration-color: #9ca3af !important;
	}

	:global(.dark) .quick-question-link:hover,
	:global(.dark .markdown-prose a.quick-question-link:hover),
	:global(.dark .markdown-prose a[href='#quickstart']:hover),
	:global(.dark .markdown-prose a[href='#quick-question']:hover) {
		color: #d1d5db !important;
		text-decoration: underline dashed #e5e7eb !important;
		text-decoration-color: #e5e7eb !important;
	}
</style>
