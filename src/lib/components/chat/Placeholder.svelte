<script lang="ts">
	import { toast } from 'svelte-sonner';
	import { marked } from 'marked';
	import DOMPurify from 'dompurify';

	import { onMount, getContext, tick, createEventDispatcher } from 'svelte';
	import { blur, fade } from 'svelte/transition';

	const dispatch = createEventDispatcher();

	import { getChatList } from '$lib/apis/chats';
	import { updateFolderById } from '$lib/apis/folders';

	import {
		config,
		user,
		models as _models,
		temporaryChatEnabled,
		selectedFolder,
		chats,
		currentChatPage
	} from '$lib/stores';
	import { sanitizeResponseContent, extractCurlyBraceWords } from '$lib/utils';
	import { WEBUI_API_BASE_URL, WEBUI_BASE_URL } from '$lib/constants';

	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import EyeSlash from '$lib/components/icons/EyeSlash.svelte';
	import MessageInput from './MessageInput.svelte';
	import FolderPlaceholder from './Placeholder/FolderPlaceholder.svelte';
	import FolderTitle from './Placeholder/FolderTitle.svelte';

	const i18n = getContext('i18n');

	export let createMessagePair: Function;
	export let stopResponse: Function;

	export let autoScroll = false;

	export let atSelectedModel: Model | undefined;
	export let selectedModels: [''];

	export let history;

	export let prompt = '';
	export let files = [];
	export let messageInput = null;

	export let selectedToolIds = [];
	export let selectedFilterIds = [];
	export let pendingOAuthTools = [];

	export let showCommands = false;

	export let imageGenerationEnabled = false;
	export let codeInterpreterEnabled = false;
	export let webSearchEnabled = false;

	export let onUpload: Function = (e) => {};
	export let onSelect = (e) => {};
	export let onChange = (e) => {};

	export let toolServers = [];

	export let dragged = false;

	let models = [];
	let selectedModelIdx = 0;

	const SCENARIOS = [
		{
			label: { en: 'Product Recommendation', zh: '产品推荐' },
			greeting: {
				en: 'Let me help you with Product Recommendation.',
				zh: '我可以帮你进行产品推荐'
			},
			placeholder: {
				en: 'Recommend me a dock with 4 USB-A ports...',
				zh: '给我推荐一个有4个USB-A口的扩展坞'
			}
		},
		{
			label: { en: 'Amazon Listing', zh: '亚马逊模板' },
			greeting: {
				en: 'Let me help you with Amazon Listing Template.',
				zh: '我可以帮你生成亚马逊模板'
			},
			placeholder: {
				en: 'Generate amazon listing for TBT5 Smart Dock...',
				zh: '给联想TBT5 Smart Dock生成一个亚马逊上架模板'
			}
		},
		{
			label: { en: 'Report Generation', zh: '产品报告' },
			greeting: { en: 'Let me help you with report Generation.', zh: '我可以帮你生成产品报告' },
			placeholder: {
				en: 'Give me product report for X9 Earbuds-NA Version...',
				zh: '针对X9 Earbuds-NA Version生成一个报告'
			}
		},
		{
			label: { en: 'Product Q&A', zh: '产品问答' },
			greeting: { en: 'Let me help you with Product Q&A.', zh: '我可以帮你查询产品信息' },
			placeholder: {
				en: 'Give me specifications about Headset 6550',
				zh: '帮我查下6550这款耳机的规格'
			}
		}
	];

	const scenario = SCENARIOS[Math.floor(Math.random() * SCENARIOS.length)];

	const isChinese = (lang) => lang?.startsWith('zh');

	$: scenarioGreeting = isChinese($i18n.language) ? scenario.greeting.zh : scenario.greeting.en;
	$: scenarioPlaceholder = isChinese($i18n.language)
		? scenario.placeholder.zh
		: scenario.placeholder.en;

	$: if (selectedModels.length > 0) {
		selectedModelIdx = models.length - 1;
	}

	$: models = selectedModels.map((id) => $_models.find((m) => m.id === id));
</script>

<div
	class="m-auto w-full max-w-[768px] px-4 md:px-0 flex flex-col items-center justify-center h-full fade-in-interface"
	style="margin-top: -7.5vh;"
>
	{#if $temporaryChatEnabled}
		<Tooltip
			content={$i18n.t("This chat won't appear in history and your messages will not be saved.")}
			className="w-full flex justify-center mb-0.5"
			placement="top"
		>
			<div class="flex items-center gap-2 text-gray-500 text-base my-2 w-fit">
				<EyeSlash strokeWidth="2.5" className="size-4" />{$i18n.t('Temporary Chat')}
			</div>
		</Tooltip>
	{/if}

	<div class="w-full font-primary">
		<div class="w-full flex flex-col justify-center items-center">
			{#if $selectedFolder}
				<FolderTitle
					folder={$selectedFolder}
					onUpdate={async (folder) => {
						await chats.set(await getChatList(localStorage.token, $currentChatPage));
						currentChatPage.set(1);
					}}
					onDelete={async () => {
						await chats.set(await getChatList(localStorage.token, $currentChatPage));
						currentChatPage.set(1);

						selectedFolder.set(null);
					}}
				/>
			{:else}
				<div class="w-full text-center mb-11">
					<div
						class="text-[24px] font-normal text-[#111] dark:text-gray-100"
						in:fade={{ duration: 100 }}
					>
						{scenarioGreeting}
					</div>
				</div>
			{/if}

			<div class="w-full welcome-message-input {atSelectedModel ? 'mt-2' : ''}">
				<MessageInput
					bind:this={messageInput}
					{history}
					{selectedModels}
					forceRichText={false}
					bind:files
					bind:prompt
					bind:autoScroll
					bind:selectedToolIds
					bind:selectedFilterIds
					bind:imageGenerationEnabled
					bind:codeInterpreterEnabled
					bind:webSearchEnabled
					bind:atSelectedModel
					bind:showCommands
					bind:dragged
					{pendingOAuthTools}
					{toolServers}
					{stopResponse}
					{createMessagePair}
					placeholder={scenarioPlaceholder}
					{onChange}
					{onUpload}
					on:submit={(e) => {
						dispatch('submit', e.detail);
					}}
				/>
			</div>

			<div class="flex flex-wrap gap-2 mt-4 justify-center">
				{#each SCENARIOS as s}
					<button
						class="px-4.5 py-2 rounded-full border border-gray-200 dark:border-gray-700 text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 hover:border-gray-300 dark:hover:border-gray-600 transition-colors font-primary"
						on:click={() => {
							const text = isChinese($i18n.language) ? s.placeholder.zh : s.placeholder.en;
							messageInput.setText(text);
						}}
					>
						{isChinese($i18n.language) ? s.label.zh : s.label.en}
					</button>
				{/each}
			</div>
		</div>
	</div>

	{#if $selectedFolder}
		<div
			class="mx-auto px-4 w-full max-w-[768px] font-primary min-h-62"
			in:fade={{ duration: 200, delay: 200 }}
		>
			<FolderPlaceholder folder={$selectedFolder} />
		</div>
	{/if}
</div>

<style>
	.welcome-message-input
		:global(#chat-input-container .ProseMirror p.is-editor-empty:first-child::before) {
		font-size: 16px;
	}
</style>
