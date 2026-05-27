<script lang="ts">
	import { getContext } from 'svelte';

	import {
		deleteSharedChatById,
		getChatById,
		shareChatById,
		updateChatAccessGrants
	} from '$lib/apis/chats';
	import { copyToClipboard } from '$lib/utils';

	import Modal from '../common/Modal.svelte';
	import Link from '../icons/Link.svelte';
	import XMark from '$lib/components/icons/XMark.svelte';

	export let chatId;
	export let show = false;

	let chat = null;
	let shareUrl: string | null = null;
	let copied = false;

	const i18n = getContext('i18n');

	const isDifferentChat = (_chat) => {
		if (!chat) return true;
		if (!_chat) return false;
		return chat.id !== _chat.id || chat.share_id !== _chat.share_id;
	};

	const doCopy = async (url: string) => {
		const isSafari = /^((?!chrome|android).)*safari/i.test(navigator.userAgent);
		if (isSafari) {
			await navigator.clipboard
				.write([new ClipboardItem({ 'text/plain': new Blob([url], { type: 'text/plain' }) })])
				.catch(() => {});
		} else {
			copyToClipboard(url);
		}
		copied = true;
	};

	// State 1 → shared: create share link, set public, then auto-copy
	const handleCopyLink = async () => {
		const sharedChat = await shareChatById(localStorage.token, chatId);
		const url = `${window.location.origin}/s/${sharedChat.share_id}`;

		// Set access to public immediately after sharing
		await updateChatAccessGrants(localStorage.token, chatId, [
			{ principal_type: 'user', principal_id: '*', permission: 'read' }
		]).catch((e) => console.warn('Failed to set public access:', e));

		chat = await getChatById(localStorage.token, chatId);
		shareUrl = url;
		await doCopy(url);
	};

	const handleDelete = async () => {
		const res = await deleteSharedChatById(localStorage.token, chatId);
		if (res) {
			chat = await getChatById(localStorage.token, chatId);
			shareUrl = null;
			copied = false;
		}
	};

	$: if (show) {
		(async () => {
			shareUrl = null;
			copied = false;
			if (chatId) {
				const _chat = await getChatById(localStorage.token, chatId);
				if (isDifferentChat(_chat)) {
					chat = _chat;
				}
				// Existing share: show URL bar, no auto-copy
				if (_chat?.share_id) {
					shareUrl = `${window.location.origin}/s/${_chat.share_id}`;
				}
			} else {
				chat = null;
			}
		})();
	}
</script>

<Modal bind:show size="sm">
	<div class="px-[1.5rem] py-5 flex flex-col gap-4">
		<!-- Header -->
		<div class="flex items-center justify-between">
			<h3 class="text-base font-semibold dark:text-gray-100">{$i18n.t('Share Chat')}</h3>
			<button
				class="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 transition"
				aria-label={$i18n.t('Close')}
				on:click={() => {
					show = false;
				}}
			>
				<XMark className="size-5" />
			</button>
		</div>

		{#if chat}
			{#if shareUrl}
				<!-- Shared state: URL bar + secondary row -->
				<div class="flex flex-col gap-2">
					<!-- URL bar -->
					<div
						class="flex items-center gap-1.5 bg-gray-50 dark:bg-gray-850 border border-gray-200 dark:border-gray-700 rounded-lg px-3 py-1.5"
					>
						<span
							class="flex-1 text-sm text-gray-500 dark:text-gray-400 truncate min-w-0 font-mono"
						>
							{shareUrl}
						</span>
						<button
							class="shrink-0 flex items-center gap-1 text-sm font-medium px-2.5 py-1 rounded-md transition
								{copied
								? 'border border-gray-300 dark:border-gray-600 text-gray-500 dark:text-gray-400'
								: 'bg-gray-900 hover:bg-gray-800 dark:bg-gray-100 dark:hover:bg-white text-white dark:text-gray-900'}"
							on:click={() => doCopy(shareUrl)}
						>
							{#if copied}
								<svg
									xmlns="http://www.w3.org/2000/svg"
									viewBox="0 0 20 20"
									fill="currentColor"
									class="size-3"
								>
									<path
										fill-rule="evenodd"
										d="M16.704 4.153a.75.75 0 0 1 .143 1.052l-8 10.5a.75.75 0 0 1-1.127.075l-4.5-4.5a.75.75 0 0 1 1.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 0 1 1.05-.143Z"
										clip-rule="evenodd"
									/>
								</svg>
								{$i18n.t('Copied')}
							{:else}
								{$i18n.t('Copy Link')}
							{/if}
						</button>
					</div>

					<!-- Secondary row: success feedback (left) + delete (right) -->
					<div class="flex items-center justify-between px-0.5">
						<span
							class="text-xs {copied
								? 'text-green-600 dark:text-green-500 flex items-center gap-1'
								: 'invisible'}"
						>
							{#if copied}
								<svg
									xmlns="http://www.w3.org/2000/svg"
									viewBox="0 0 20 20"
									fill="currentColor"
									class="size-3 shrink-0"
								>
									<path
										fill-rule="evenodd"
										d="M16.704 4.153a.75.75 0 0 1 .143 1.052l-8 10.5a.75.75 0 0 1-1.127.075l-4.5-4.5a.75.75 0 0 1 1.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 0 1 1.05-.143Z"
										clip-rule="evenodd"
									/>
								</svg>
								{$i18n.t('Share link copied to clipboard.')}
							{:else}
								&nbsp;
							{/if}
						</span>
						<button
							class="text-xs text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-300 underline underline-offset-2 transition"
							on:click={handleDelete}
						>
							{$i18n.t('delete this link')}
						</button>
					</div>
				</div>
			{:else}
				<!-- State 1: no share link yet -->
				<div class="flex flex-col gap-4">
					<p class="text-sm text-gray-500 dark:text-gray-400 leading-relaxed">
						{$i18n.t(
							"Messages you send after creating your link won't be shared. Users with the URL will be able to view the shared chat."
						)}
					</p>
					<div class="flex justify-end">
						<button
							class="flex items-center gap-1.5 px-4 py-2 text-sm font-medium rounded-3xl bg-gray-900 hover:bg-gray-800 text-white dark:bg-gray-100 dark:hover:bg-white dark:text-gray-900 transition"
							type="button"
							on:click={handleCopyLink}
						>
							<Link />
							{$i18n.t('Copy Link')}
						</button>
					</div>
				</div>
			{/if}
		{/if}
	</div>
</Modal>
