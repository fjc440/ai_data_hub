<script lang="ts">
	import { getContext, createEventDispatcher, tick } from 'svelte';
	import { fly } from 'svelte/transition';
	import { goto } from '$app/navigation';

	import { chats, chatId as currentChatId } from '$lib/stores';
	import { cloneChatById, archiveChatById, deleteChatById, updateChatById, getChatList } from '$lib/apis/chats';
	import { toast } from 'svelte-sonner';

	import ChatMenu from './ChatMenu.svelte';
	import DeleteConfirmDialog from '$lib/components/common/ConfirmDialog.svelte';
	import ShareChatModal from '$lib/components/chat/ShareChatModal.svelte';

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

	// Share modal
	let showShareChatModal = false;
	let shareChatId = '';

	// Inline rename state
	let renameId: string | null = null;
	let renameTitle = '';
	let renameSaving = false;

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

	const startRename = async (chat) => {
		renameId = chat.id;
		renameTitle = chat.title;
		// Wait for the input to be rendered, then focus it
		await tick();
		setTimeout(() => {
			const input = document.getElementById(`recent-rename-input-${chat.id}`);
			if (input) {
				input.focus();
				(input as HTMLInputElement).select();
			}
		}, 0);
	};

	const commitRename = async () => {
		if (!renameId || renameSaving) return;
		const trimmed = renameTitle.trim();
		if (!trimmed) {
			toast.error($i18n.t('Title cannot be an empty string.'));
			return;
		}
		renameSaving = true;
		await updateChatById(localStorage.token, renameId, { title: trimmed });
		chats.set(await getChatList(localStorage.token, 1));
		renameSaving = false;
		renameId = null;
		renameTitle = '';
		dispatch('change');
	};

	const cancelRename = () => {
		renameId = null;
		renameTitle = '';
	};

	const renameKeydown = (e: KeyboardEvent) => {
		if (e.key === 'Enter') {
			e.preventDefault();
			commitRename();
		} else if (e.key === 'Escape') {
			e.preventDefault();
			cancelRename();
		}
	};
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

<ShareChatModal bind:show={showShareChatModal} chatId={shareChatId} />

{#if show && rect}
	<!-- svelte-ignore a11y-click-events-have-key-events -->
	<!-- svelte-ignore a11y-no-static-element-interactions -->
	<div class="fixed inset-0 z-40" on:click={() => { if (!renameId) dispatch('close'); }} />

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
						{#if renameId === chat.id}
							<!-- Inline rename input -->
							<div class="flex items-center gap-1 px-2.5 py-[6px] rounded-lg bg-gray-100 dark:bg-gray-800">
								<input
									id="recent-rename-input-{chat.id}"
									type="text"
									bind:value={renameTitle}
									on:keydown={renameKeydown}
									on:blur={commitRename}
									disabled={renameSaving}
									class="flex-1 bg-transparent text-[13px] text-[#111] dark:text-white outline-none min-w-0 truncate"
									placeholder={renameSaving ? $i18n.t('Saving...') : ''}
								/>
								<button
									type="button"
									class="shrink-0 text-gray-400 hover:text-red-500 transition p-0.5"
									on:mousedown|preventDefault={cancelRename}
									aria-label={$i18n.t('Cancel')}
								>
									<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="w-3.5 h-3.5">
										<path d="M2.22 2.22a.75.75 0 0 1 1.06 0L8 6.94l4.72-4.72a.75.75 0 1 1 1.06 1.06L9.06 8l4.72 4.72a.75.75 0 1 1-1.06 1.06L8 9.06l-4.72 4.72a.75.75 0 0 1-1.06-1.06L6.94 8 2.22 3.28a.75.75 0 0 1 0-1.06Z"/>
									</svg>
								</button>
							</div>
						{:else}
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
									shareHandler={() => {
										shareChatId = chat.id;
										showShareChatModal = true;
									}}
									moveChatHandler={() => {}}
									cloneChatHandler={() => cloneChat(chat.id)}
									archiveChatHandler={() => archiveChat(chat.id)}
									renameHandler={() => startRename(chat)}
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
						{/if}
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
