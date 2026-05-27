<script lang="ts">
	import { getContext, createEventDispatcher } from 'svelte';
	import { fly } from 'svelte/transition';
	import { goto } from '$app/navigation';

	import { chats, chatId as currentChatId } from '$lib/stores';
	import { cloneChatById, archiveChatById, deleteChatById } from '$lib/apis/chats';

	import ChatMenu from './ChatMenu.svelte';
	import DeleteConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';

	const i18n = getContext('i18n');
	const dispatch = createEventDispatcher();

	export let show = false;
	export let shiftKey = false;
	export let buttonEl: HTMLElement | null = null;

	$: rect = show && buttonEl ? buttonEl.getBoundingClientRect() : null;
	$: top = rect ? Math.min(rect.top, window.innerHeight - 24) : 0;
	$: maxH = rect ? `min(400px, calc(100vh - ${top}px - 16px))` : '400px';

	// Delete confirmation
	let showDeleteConfirm = false;
	let deletingChatId: string | null = null;

	async function archiveChat(id: string) {
		await archiveChatById(localStorage.token, id);
		dispatch('change');
	}

	async function cloneChat(id: string) {
		await cloneChatById(localStorage.token, id);
		dispatch('change');
	}

	async function deleteChat(id: string) {
		await deleteChatById(localStorage.token, id);
		dispatch('change');
	}
</script>

{#if showDeleteConfirm}
	<DeleteConfirmDialog
		bind:show={showDeleteConfirm}
		title={$i18n.t('Delete chat?')}
		onConfirm={() => {
			if (deletingChatId) deleteChat(deletingChatId);
			deletingChatId = null;
		}}
	/>
{/if}

{#if show && rect}
	<!-- svelte-ignore a11y-click-events-have-key-events -->
	<!-- svelte-ignore a11y-no-static-element-interactions -->
	<div class="fixed inset-0 z-40" on:click={() => dispatch('close')} />

	<div
		class="fixed z-50 w-[280px] rounded-xl
		       bg-white dark:bg-gray-900
		       border border-[#ebebeb] dark:border-gray-800
		       shadow-[0_4px_24px_rgba(0,0,0,0.10)] dark:shadow-[0_4px_24px_rgba(0,0,0,0.4)]
		       overflow-hidden"
		style="top: {top}px; left: 53px;"
		transition:fly={{ x: -8, duration: 140, opacity: 0 }}
	>
		<!-- Header -->
		<div class="px-3.5 pt-3 pb-1 text-[11px] font-semibold text-gray-400 dark:text-gray-500 uppercase tracking-wider select-none">
			{$i18n.t('Recents')}
		</div>

		<!-- Chat rows -->
		<div class="pb-1.5 overflow-y-auto scrollbar-hidden" style="max-height: {maxH};">
			{#if $chats}
				{#each ($chats).slice(0, 10) as chat (chat.id)}
					<div class="group relative mx-1.5">
						<!-- Navigation link — pr-8 leaves room for the "..." button -->
						<a
							href="/c/{chat.id}"
							class="flex items-center px-2.5 py-[7px] pr-8 rounded-lg text-[13px] truncate
							       {chat.id === $currentChatId
							           ? 'bg-gray-100 dark:bg-gray-800 text-[#111] dark:text-white font-medium'
							           : 'text-[#555] dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-800 hover:text-[#111] dark:hover:text-white'}"
							draggable="false"
							on:click={(e) => {
								e.preventDefault();
								dispatch('close');
								goto('/c/' + chat.id);
							}}
						>
							<span class="truncate">{chat.title}</span>
						</a>

						<!-- More actions button — only visible on group hover -->
						<div class="absolute right-1 top-1/2 -translate-y-1/2 hidden group-hover:flex items-center">
							<ChatMenu
								chatId={chat.id}
								shareHandler={() => {}}
								moveChatHandler={() => {}}
								cloneChatHandler={() => cloneChat(chat.id)}
								archiveChatHandler={() => archiveChat(chat.id)}
								renameHandler={() => {
									dispatch('close');
									goto('/c/' + chat.id);
								}}
								deleteHandler={() => { deletingChatId = chat.id; showDeleteConfirm = true; }}
								onClose={() => {}}
								onPinChange={() => dispatch('change')}
							>
								<button
									aria-label={$i18n.t('More')}
									class="flex size-6 items-center justify-center rounded-md
									       text-gray-400 hover:bg-[#e5e5e5] dark:hover:bg-gray-700
									       hover:text-[#111] dark:hover:text-white transition-none"
								>
									<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="w-3.5 h-3.5">
										<path d="M2 8a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0ZM6.5 8a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0ZM12.5 6.5a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3Z"/>
									</svg>
								</button>
							</ChatMenu>
						</div>
					</div>
				{/each}
			{:else}
				<div class="mx-1.5 px-2.5 py-3 text-xs text-gray-400 dark:text-gray-500">
					{$i18n.t('Loading...')}
				</div>
			{/if}
		</div>
	</div>
{/if}
