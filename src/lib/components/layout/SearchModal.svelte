<script lang="ts">
	import { toast } from 'svelte-sonner';
	import { getContext, onDestroy, onMount, tick } from 'svelte';
	const i18n = getContext('i18n');

	import Modal from '$lib/components/common/Modal.svelte';
	import SearchInput from './Sidebar/SearchInput.svelte';
	import { getChatById, getChatList, getChatListBySearchText } from '$lib/apis/chats';
	import Spinner from '../common/Spinner.svelte';

	import dayjs from '$lib/dayjs';
	import localizedFormat from 'dayjs/plugin/localizedFormat';
	import calendar from 'dayjs/plugin/calendar';
	import Loader from '../common/Loader.svelte';
	import { createMessagesList } from '$lib/utils';
	import { config, user } from '$lib/stores';
	import Messages from '../chat/Messages.svelte';
	import { goto } from '$app/navigation';
	import PencilSquare from '../icons/PencilSquare.svelte';
	import PageEdit from '../icons/PageEdit.svelte';
	dayjs.extend(calendar);
	dayjs.extend(localizedFormat);

	export let show = false;
	export let onClose = () => {};

	let actions = [
		{
			label: $i18n.t('Start a new conversation'),
			onClick: async () => {
				await goto(`/${query ? `?q=${query}` : ''}`);
				show = false;
				onClose();
			},
			icon: PencilSquare
		}
	];

	let query = '';
	let page = 1;

	let chatList = null;

	let chatListLoading = false;
	let allChatsLoaded = false;

	let searchDebounceTimeout;

	let selectedIdx = null;
	let selectedChat = null;

	let selectedModels = [''];
	let history = null;
	let messages = null;

	$: if (!chatListLoading && chatList) {
		loadChatPreview(selectedIdx);
	}

	const loadChatPreview = async (selectedIdx) => {
		if (!chatList || chatList.length === 0 || selectedIdx === null) {
			selectedChat = null;
			messages = null;
			history = null;
			selectedModels = [''];
			return;
		}

		const selectedChatIdx = selectedIdx - actions.length;
		if (selectedChatIdx < 0 || selectedChatIdx >= chatList.length) {
			selectedChat = null;
			messages = null;
			history = null;
			selectedModels = [''];
			return;
		}

		const chatId = chatList[selectedChatIdx].id;

		const chat = await getChatById(localStorage.token, chatId).catch(async (error) => {
			return null;
		});

		if (chat) {
			selectedChat = chat;
			if (chat?.chat?.history) {
				selectedModels =
					(chat?.chat?.models ?? undefined) !== undefined
						? chat?.chat?.models
						: [chat?.chat?.models ?? ''];

				history = chat?.chat?.history;
				messages = createMessagesList(chat?.chat?.history, chat?.chat?.history?.currentId);

				// scroll to the bottom of the messages container
				await tick();
				const messagesContainerElement = document.getElementById('chat-preview-messages');
				if (messagesContainerElement) {
					messagesContainerElement.scrollTop = messagesContainerElement.scrollHeight;
				}
			} else {
				messages = [];
			}
		} else {
			toast.error($i18n.t('Failed to load chat preview'));
			selectedChat = null;
			messages = null;
			history = null;
			selectedModels = [''];
			return;
		}
	};

	const searchHandler = async () => {
		if (!show) {
			return;
		}

		if (searchDebounceTimeout) {
			clearTimeout(searchDebounceTimeout);
		}

		page = 1;
		chatList = null;
		if (query === '') {
			chatList = await getChatList(localStorage.token, page);
		} else {
			searchDebounceTimeout = setTimeout(async () => {
				chatList = await getChatListBySearchText(localStorage.token, query, page);

				if ((chatList ?? []).length === 0) {
					allChatsLoaded = true;
				} else {
					allChatsLoaded = false;
				}
			}, 500);
		}

		selectedChat = null;
		messages = null;
		history = null;
		selectedModels = [''];

		if ((chatList ?? []).length === 0) {
			allChatsLoaded = true;
		} else {
			allChatsLoaded = false;
		}
	};

	const loadMoreChats = async () => {
		chatListLoading = true;
		page += 1;

		let newChatList = [];

		if (query) {
			newChatList = await getChatListBySearchText(localStorage.token, query, page);
		} else {
			newChatList = await getChatList(localStorage.token, page);
		}

		// once the bottom of the list has been reached (no results) there is no need to continue querying
		allChatsLoaded = newChatList.length === 0;

		if (newChatList.length > 0) {
			const existingIds = new Set(chatList.map((c) => c.id));
			const uniqueNewChats = newChatList.filter((c) => !existingIds.has(c.id));
			chatList = [...chatList, ...uniqueNewChats];
		}

		chatListLoading = false;
	};

	$: if (show) {
		searchHandler();
	}

	const onKeyDown = (e) => {
		const searchOptions = document.getElementById('search-options-container');
		if (searchOptions || !show) {
			return;
		}

		if (e.code === 'Escape') {
			show = false;
			onClose();
		} else if (e.code === 'Enter') {
			const item = document.querySelector(`[data-arrow-selected="true"]`);
			if (item) {
				item?.click();
				show = false;
			}

			return;
		} else if (e.code === 'ArrowDown') {
			const searchInput = document.getElementById('search-input');

			if (searchInput) {
				// check if focused on the search input
				if (document.activeElement === searchInput) {
					searchInput.blur();
					selectedIdx = 0;
					return;
				}
			}

			selectedIdx = Math.min(selectedIdx + 1, (chatList ?? []).length - 1 + actions.length);
		} else if (e.code === 'ArrowUp') {
			if (selectedIdx === 0) {
				const searchInput = document.getElementById('search-input');

				if (searchInput) {
					// check if focused on the search input
					if (document.activeElement !== searchInput) {
						searchInput.focus();
						selectedIdx = 0;
						return;
					}
				}
			}

			selectedIdx = Math.max(selectedIdx - 1, 0);
		}

		const item = document.querySelector(`[data-arrow-selected="true"]`);
		item?.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
	};

	onMount(() => {
		actions = [
			...actions,
			...(($config?.features?.enable_notes ?? false) &&
			($user?.role === 'admin' || ($user?.permissions?.features?.notes ?? true))
				? [
						{
							label: $i18n.t('Create a new note'),
							onClick: async () => {
								await goto(`/notes?content=${query}`);
								show = false;
								onClose();
							},
							icon: PageEdit
						}
					]
				: [])
		];

		document.addEventListener('keydown', onKeyDown);
	});

	onDestroy(() => {
		if (searchDebounceTimeout) {
			clearTimeout(searchDebounceTimeout);
		}
		document.removeEventListener('keydown', onKeyDown);
	});
</script>

<Modal
	size="lg"
	bind:show
	containerClassName="p-4"
	className="bg-white dark:bg-gray-900 rounded-[28px] overflow-hidden"
>
	<div class="dark:text-gray-300 text-gray-700 fade-in-interface">
		<div class="px-5 pt-3 pb-3 border-b border-[#ececec] dark:border-gray-800">
			<SearchInput
				bind:value={query}
				on:input={searchHandler}
				placeholder={$i18n.t('Search conversations...')}
				showClearButton={true}
				className="flex h-9 items-center gap-4"
				iconClassName="self-center pl-0.5 pr-1.5 text-[#999] dark:text-gray-400"
				inputClassName="flex-1 bg-transparent text-[14px] text-[#111] placeholder:text-[#999] dark:text-gray-100 dark:placeholder:text-gray-500 outline-hidden"
				onFocus={() => {
					selectedIdx = null;
					messages = null;
				}}
				onKeydown={(e) => {
					if (e.code === 'Enter' && (chatList ?? []).length > 0) {
						const item = document.querySelector(`[data-arrow-selected="true"]`);
						if (item) {
							item?.click();
						}

						show = false;
						return;
					} else if (e.code === 'ArrowDown') {
						selectedIdx = Math.min(selectedIdx + 1, (chatList ?? []).length - 1 + actions.length);
					} else if (e.code === 'ArrowUp') {
						selectedIdx = Math.max(selectedIdx - 1, 0);
					} else {
						selectedIdx = 0;
					}

					const item = document.querySelector(`[data-arrow-selected="true"]`);
					item?.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
				}}
			/>
		</div>

		<div class="flex overflow-hidden" style="height: min(35rem, calc(100vh - 8rem));">
			<div
				class="flex flex-col overflow-hidden w-full md:w-[380px] md:shrink-0 border-r border-[#f3f3f3] dark:border-gray-800 bg-white dark:bg-gray-900"
			>
				<div class="shrink-0 border-b border-[#f0f0f0] dark:border-gray-800">
					<div
						class="w-full text-[11px] uppercase tracking-wide text-[#999] dark:text-gray-500 font-semibold pt-4 pb-1.5 px-5"
					>
						{$i18n.t('Actions')}
					</div>

					<div class="px-3 pb-3">
						{#each actions as action, idx (action.label)}
							<button
								class="w-full flex items-center gap-2.5 rounded-xl text-[13px] py-2 px-2 text-[#676767] dark:text-gray-300 hover:bg-[#f5f5f5] dark:hover:bg-gray-850 {selectedIdx ===
								idx
									? 'bg-[#f5f5f5] dark:bg-gray-850 text-[#111] dark:text-white'
									: ''}"
								data-arrow-selected={selectedIdx === idx ? 'true' : undefined}
								draggable="false"
								on:mouseenter={() => {
									selectedIdx = idx;
								}}
								on:click={async () => {
									await action.onClick();
								}}
							>
								<div class="shrink-0">
									<svelte:component this={action.icon} />
								</div>
								<div class="flex-1 text-left">
									<div class="text-ellipsis line-clamp-1 w-full">
										{$i18n.t(action.label)}
									</div>
								</div>
							</button>
						{/each}
					</div>
				</div>

				<div class="min-h-0 flex-1 overflow-y-auto scrollbar-hidden">
					{#if chatList}
						{#if chatList.length === 0}
							<div class="text-xs text-gray-500 dark:text-gray-400 text-center px-5 py-4">
								{$i18n.t('No results found')}
							</div>
						{/if}

						{#each chatList as chat, idx (chat.id)}
							{#if idx === 0 || (idx > 0 && chat.time_range !== chatList[idx - 1].time_range)}
								<div
									class="w-full text-[11px] uppercase tracking-wide text-[#999] dark:text-gray-500 font-semibold {idx ===
									0
										? 'pt-5'
										: 'pt-6'} pb-1.5 px-5"
								>
									{$i18n.t(chat.time_range)}
									<!-- localisation keys for time_range to be recognized from the i18next parser (so they don't get automatically removed):
								{$i18n.t('Today')}
								{$i18n.t('Yesterday')}
								{$i18n.t('Previous 7 days')}
								{$i18n.t('Previous 30 days')}
								{$i18n.t('January')}
								{$i18n.t('February')}
								{$i18n.t('March')}
								{$i18n.t('April')}
								{$i18n.t('May')}
								{$i18n.t('June')}
								{$i18n.t('July')}
								{$i18n.t('August')}
								{$i18n.t('September')}
								{$i18n.t('October')}
								{$i18n.t('November')}
								{$i18n.t('December')}
								-->
								</div>
							{/if}

							<a
								class="w-full flex items-center justify-between gap-3 text-left text-[13px] py-2.5 px-5 hover:bg-[#fafafa] dark:hover:bg-gray-850 transition-colors {selectedIdx ===
								idx + actions.length
									? 'bg-[#f5f5f5] dark:bg-gray-850'
									: ''}"
								href="/c/{chat.id}"
								draggable="false"
								data-arrow-selected={selectedIdx === idx + actions.length ? 'true' : undefined}
								on:mouseenter={() => {
									selectedIdx = idx + actions.length;
								}}
								on:click={async () => {
									await goto(`/c/${chat.id}`);
									show = false;
									onClose();
								}}
							>
								<div class="min-w-0 flex flex-1 items-center gap-3">
									<div class="text-ellipsis line-clamp-1 flex-1 text-[#111] dark:text-gray-100">
										{chat?.title}
									</div>
									<div class="shrink-0 text-[11px] text-[#999] dark:text-gray-500">
										{$i18n.t(chat.time_range)}
									</div>
								</div>
							</a>
						{/each}

						{#if !allChatsLoaded}
							<Loader
								on:visible={(e) => {
									if (!chatListLoading) {
										loadMoreChats();
									}
								}}
							>
								<div
									class="w-full flex justify-center py-4 text-xs animate-pulse items-center gap-2"
								>
									<Spinner className=" size-4" />
									<div class=" ">{$i18n.t('Loading...')}</div>
								</div>
							</Loader>
						{/if}
					{:else}
						<div class="w-full h-full flex justify-center items-center">
							<Spinner className="size-5" />
						</div>
					{/if}
				</div>
			</div>
			<div
				id="chat-preview"
				class="hidden md:flex md:flex-1 w-full overflow-hidden bg-[#fafafa] dark:bg-gray-950/40"
			>
				<div class="w-full h-full flex flex-col text-[13px]">
					<div
						class="shrink-0 flex items-center justify-between gap-4 px-5 pt-5 pb-2 bg-[#fafafa] dark:bg-gray-950/40"
					>
						{#if selectedChat?.id}
							<div class="min-w-0">
								<div class="text-[15px] font-semibold text-[#111] dark:text-gray-100 truncate">
									{selectedChat?.title ?? $i18n.t('Conversation')}
								</div>
							</div>
							<a
								href="/c/{selectedChat?.id}"
								class="shrink-0 flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[#e7e7e7] dark:border-gray-800 text-[12px] text-[#676767] bg-white hover:bg-[#f5f5f5] dark:bg-gray-900 dark:hover:bg-gray-850 transition"
								on:click={() => {
									show = false;
									onClose();
								}}
							>
								&gt; {$i18n.t('Open chat')}
							</a>
						{:else}
							<div class="h-8 w-full"></div>
						{/if}
					</div>
					<div
						id="chat-preview-messages"
						class="min-h-0 flex-1 overflow-y-auto scrollbar-hidden @container"
					>
						{#if messages === null}
							<div
								class="w-full h-full flex justify-center items-center text-gray-500 dark:text-gray-400 text-sm"
							>
								{$i18n.t('Select a conversation to preview')}
							</div>
						{:else}
							<Messages
								className="h-full flex pt-0 pb-8 w-full"
								chatId={`chat-preview-${selectedChat?.id ?? ''}`}
								user={$user}
								readOnly={true}
								{selectedModels}
								bind:history
								bind:messages
								autoScroll={true}
								sendMessage={() => {}}
								continueResponse={() => {}}
								regenerateResponse={() => {}}
							/>
						{/if}
					</div>
				</div>
			</div>
		</div>
	</div>
</Modal>

<style>
	#chat-preview-messages :global(.markdown-prose),
	#chat-preview-messages :global(.markdown-prose-sm) {
		font-size: 13px;
		line-height: 1.6;
	}

	#chat-preview-messages :global(.markdown-prose p),
	#chat-preview-messages :global(.markdown-prose-sm p) {
		margin-top: 0.25rem;
		margin-bottom: 0.25rem;
	}

	#chat-preview-messages :global(.chat-user .rounded-3xl) {
		font-size: 13px !important;
		line-height: 1.6 !important;
		padding: 0.5rem 0.875rem !important;
	}

	#chat-preview,
	#chat-preview-messages {
		overscroll-behavior: contain;
	}
</style>
