<script lang="ts">
	import { getContext } from 'svelte';

	type MenuOption = ListOption | string;

	interface GroupOption {
		label: string;
		options: MenuOption[];
	}

	interface ListOption {
		label: string;
		value: string;
		disabled?: boolean;
	}

	interface IntentMenuSchema {
		title: string;
		description?: string;
		select_type: 'single' | 'multi';
		layout: 'groups' | 'list';
		groups?: GroupOption[];
		options?: MenuOption[];
	}

	export let schema: IntentMenuSchema;
	export let onSelect: (text: string) => void = () => {};

	const menuSelectHandler = getContext<((text: string) => void) | undefined>('menuSelectHandler');
	const submit = (text: string) => (menuSelectHandler ?? onSelect)(text);

	// Restore submitted state from history when component is recreated (chat switch / reload).
	const _restoredText = getContext<string | null>('menuSubmittedText') ?? null;

	let selectedOptions: Set<string> = new Set();
	let submittedText: string | null = _restoredText;
	let panelWidth = 0;

	// For multi-select: re-populate individual selections from the joined string.
	if (_restoredText && schema.select_type === 'multi') {
		_restoredText.split(', ').forEach((t) => selectedOptions.add(t));
	}

	function getSubmitText(option: MenuOption): string {
		if (typeof option === 'string') return option;
		// groups: 回传裸 value(intent_key),对齐 route_product 的 selected_intent 回流
		if (schema.layout === 'groups') return option.value || option.label;
		return option.value ? `${option.label} (PN: ${option.value})` : option.label;
	}

	function getOptionLabel(option: MenuOption): string {
		return typeof option === 'string' ? option : option.label;
	}

	function measureTextUnits(text: string): number {
		return [...text].reduce(
			(total, char) => total + ((char.codePointAt(0) ?? 0) <= 0xff ? 1 : 2),
			0
		);
	}

	function isSelected(text: string): boolean {
		return submittedText === text || selectedOptions.has(text);
	}

	function isOptionDisabled(option: MenuOption): boolean {
		return typeof option !== 'string' && option.disabled === true;
	}

	function handleOptionClick(option: MenuOption) {
		if (submittedText !== null || isOptionDisabled(option)) return;
		const text = getSubmitText(option);
		if (schema.select_type === 'single') {
			submittedText = text;
			submit(text);
		} else {
			if (selectedOptions.has(text)) {
				selectedOptions.delete(text);
			} else {
				selectedOptions.add(text);
			}
			selectedOptions = new Set(selectedOptions);
		}
	}

	function handleConfirm() {
		if (submittedText !== null || selectedOptions.size === 0) return;
		const text = [...selectedOptions].join(', ');
		submittedText = text;
		submit(text);
	}

	$: submitted = submittedText !== null;
	$: listOptions = schema.layout === 'list' ? (schema.options ?? []) : [];
	$: listHasMetadata = listOptions.some(
		(option) => typeof option !== 'string' && Boolean(option.value)
	);
	$: maxListOptionUnits = listOptions.reduce(
		(maxUnits, option) => Math.max(maxUnits, measureTextUnits(getOptionLabel(option))),
		0
	);
	$: useTwoColumnList =
		schema.layout === 'list' &&
		schema.select_type === 'single' &&
		listOptions.length >= 4 &&
		!listHasMetadata &&
		panelWidth >= 720 &&
		maxListOptionUnits <= 44;
</script>

<div
	bind:clientWidth={panelWidth}
	class="my-2 w-full max-w-[56rem] rounded-[28px] border border-[#e5e5e5] bg-white px-6 pb-6 pt-6 shadow-[0_1px_0_rgba(17,17,17,0.02)] dark:border-gray-800 dark:bg-gray-900"
>
	<div class="mb-3">
		<h3 class="text-[14px] font-semibold text-[#111] dark:text-gray-100">{schema.title}</h3>
	</div>

	{#if schema.description}
		<p class="pb-4 text-[14px] text-[#676767] dark:text-gray-400" style="line-height: 24px">
			{schema.description}
		</p>
	{/if}

	{#if schema.layout === 'groups' && schema.groups}
		<div class="flex gap-3">
			{#each schema.groups as group}
				<div
					class="flex flex-1 flex-col overflow-hidden rounded-[12px] border border-[#e5e7eb] dark:border-gray-700"
				>
					<div
						class="border-b border-[#e5e7eb] bg-[#fafafa] px-3.5 py-2.5 text-center text-[13px] font-semibold tracking-[0.02em] text-[#1a1a1a] dark:border-gray-700 dark:bg-gray-800/40 dark:text-gray-100"
					>
						{group.label}
					</div>
					<div class="flex flex-col gap-1.5 p-3.5">
						{#each group.options as option}
							{@const text = getSubmitText(option)}
							{@const sel = isSelected(text)}
							{@const optionDisabled = isOptionDisabled(option)}
							<button
								type="button"
								disabled={submitted || optionDisabled}
								on:click={() => handleOptionClick(option)}
								class={`w-full rounded-[6px] border px-3 py-2 text-center text-[13px] leading-[1.4] transition-all duration-150 active:scale-[0.97] ${
									sel
										? 'border-[#111] bg-[#f7f7f8] text-[#111] shadow-[0_0_0_1px_#111] dark:border-gray-100 dark:bg-white/10 dark:text-gray-100'
										: optionDisabled
											? 'cursor-not-allowed border-[#e5e7eb] bg-[#f7f7f8] text-[#aaa] opacity-60 dark:border-gray-700 dark:bg-white/5 dark:text-gray-600'
											: 'border-[#e5e7eb] bg-white text-[#1a1a1a] hover:border-[#d1d5db] hover:bg-[#f4f4f5] dark:border-gray-700 dark:bg-transparent dark:text-gray-300 dark:hover:border-gray-500 dark:hover:bg-white/5 dark:hover:text-gray-100'
								} ${submitted && !sel ? 'opacity-40' : ''} ${submitted ? 'cursor-default' : optionDisabled ? '' : 'cursor-pointer'}`}
							>
								{getOptionLabel(option)}
							</button>
						{/each}
					</div>
				</div>
			{/each}
		</div>
	{:else if schema.layout === 'list' && schema.options}
		<div class={useTwoColumnList ? 'grid grid-cols-2 gap-3' : 'space-y-2.5'}>
			{#each schema.options as option}
				{@const text = getSubmitText(option)}
				{@const sel = isSelected(text)}
				{@const label = getOptionLabel(option)}
				{@const optionDisabled = isOptionDisabled(option)}
				<button
					type="button"
					disabled={submitted || optionDisabled}
					on:click={() => handleOptionClick(option)}
					class={`w-full rounded-[26px] border px-5 py-2.5 text-left transition-all duration-150 ${
						sel
							? 'border-[#111] bg-[#f7f7f8] text-[#111] shadow-[0_0_0_1px_#111] dark:border-gray-100 dark:bg-white/10 dark:text-gray-100'
							: optionDisabled
								? 'cursor-not-allowed border-[#e5e5e5] bg-[#f7f7f8] text-[#aaa] opacity-60 dark:border-gray-700 dark:bg-white/5 dark:text-gray-600'
								: 'border-[#e5e5e5] bg-white text-[#676767] hover:border-[#999] hover:bg-[#f7f7f8] hover:text-[#111] dark:border-gray-700 dark:bg-transparent dark:text-gray-300 dark:hover:border-gray-500 dark:hover:bg-white/5 dark:hover:text-gray-100'
					} ${submitted && !sel ? 'opacity-45' : ''} ${submitted ? 'cursor-default' : optionDisabled ? '' : 'cursor-pointer'} ${useTwoColumnList ? 'min-h-[3.00rem]' : ''}`}
				>
					<span class="block text-[13px] leading-6">{label}</span>
					{#if typeof option !== 'string' && option.value}
						<span class="mt-1 block text-[12px] text-[#9b9b9b] dark:text-gray-500"
							>PN: {option.value}</span
						>
					{/if}
				</button>
			{/each}
		</div>
	{/if}

	{#if !submitted && schema.select_type === 'multi'}
		<div
			class="mt-5 flex items-center justify-end border-t border-[#f0f0f0] pt-4 dark:border-gray-800"
		>
			<button
				type="button"
				disabled={selectedOptions.size === 0}
				on:click={handleConfirm}
				class={`rounded-full px-5 py-2.5 text-[13px] font-medium transition-all ${
					selectedOptions.size > 0
						? 'bg-[#111] text-white hover:bg-[#333] dark:bg-gray-200 dark:text-gray-900 dark:hover:bg-gray-300'
						: 'cursor-not-allowed bg-[#f2f2f2] text-[#bbb] dark:bg-gray-800 dark:text-gray-600'
				}`}
			>
				Confirm
			</button>
		</div>
	{/if}
</div>
