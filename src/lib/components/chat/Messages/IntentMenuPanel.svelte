<script lang="ts">
	import { getContext } from 'svelte';

	interface GroupOption {
		label: string;
		options: string[];
	}

	interface ListOption {
		label: string;
		value: string;
	}

	interface IntentMenuSchema {
		title: string;
		description?: string;
		select_type: 'single' | 'multi';
		layout: 'groups' | 'list';
		groups?: GroupOption[];
		options?: ListOption[];
	}

	export let schema: IntentMenuSchema;
	export let onSelect: (text: string) => void = () => {};

	const menuSelectHandler = getContext<((text: string) => void) | undefined>('menuSelectHandler');
	const submit = (text: string) => (menuSelectHandler ?? onSelect)(text);

	// Restore submitted state from history when component is recreated (chat switch / reload).
	const _restoredText = getContext<string | null>('menuSubmittedText') ?? null;

	let selectedOptions: Set<string> = new Set();
	let submittedText: string | null = _restoredText;

	// For multi-select: re-populate individual selections from the joined string.
	if (_restoredText && schema.select_type === 'multi') {
		_restoredText.split(', ').forEach((t) => selectedOptions.add(t));
	}

	function getSubmitText(option: ListOption | string): string {
		if (typeof option === 'string') return option;
		return option.value ? `${option.label} (PN: ${option.value})` : option.label;
	}

	function isSelected(text: string): boolean {
		return submittedText === text || selectedOptions.has(text);
	}

	function handleOptionClick(option: ListOption | string) {
		if (submittedText !== null) return;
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
</script>

<div
	class="my-2 w-4/5 rounded-2xl border border-gray-100 bg-white px-5 pb-6 pt-6 dark:border-gray-800 dark:bg-gray-900"
>
	<!-- Header: icon + title + description -->
	<div class="mb-3 flex items-center gap-2">
		<svg
			class="h-4 w-4 flex-shrink-0 text-gray-500 dark:text-gray-400"
			viewBox="0 0 20 20"
			fill="currentColor"
			aria-hidden="true"
		>
			<path
				fill-rule="evenodd"
				d="M2 4.75A.75.75 0 0 1 2.75 4h14.5a.75.75 0 0 1 0 1.5H2.75A.75.75 0 0 1 2 4.75Zm0 4.08a.75.75 0 0 1 .75-.75h9.5a.75.75 0 0 1 0 1.5h-9.5a.75.75 0 0 1-.75-.75Zm0 4.08a.75.75 0 0 1 .75-.75h6.5a.75.75 0 0 1 0 1.5h-6.5a.75.75 0 0 1-.75-.75Z"
				clip-rule="evenodd"
			/>
		</svg>
		<span class="text-sm font-semibold text-gray-800 dark:text-gray-100">{schema.title}</span>
	</div>

	{#if schema.description}
		<p class="pb-4 text-sm text-gray-500 dark:text-gray-400" style="line-height: 22px">{schema.description}</p>
	{/if}

	<!-- Groups layout -->
	{#if schema.layout === 'groups' && schema.groups}
		<div class="space-y-3">
			{#each schema.groups as group}
				<div class="flex items-start gap-4">
					<div
						class="w-24 flex-shrink-0 pt-1.5 text-xs font-medium uppercase tracking-wide text-gray-400 dark:text-gray-500"
					>
						{group.label}
					</div>
					<div class="flex flex-wrap gap-2">
						{#each group.options as option}
							{@const text = option}
							{@const sel = isSelected(text)}
							<button
								type="button"
								disabled={submitted}
								on:click={() => handleOptionClick(option)}
								class="rounded-full border px-3.5 py-1 text-sm transition-colors
									{sel
									? 'border-transparent bg-black/5 text-gray-900 dark:bg-white/5 dark:text-gray-100'
									: 'border-gray-200 bg-white text-gray-700 hover:bg-black/5 dark:border-gray-700 dark:bg-transparent dark:text-gray-300 dark:hover:bg-white/5'}
									{submitted && !sel ? 'opacity-40' : ''}
									{submitted ? 'cursor-default' : 'cursor-pointer'}"
							>
								{option}
							</button>
						{/each}
					</div>
				</div>
			{/each}
		</div>

		<!-- List layout -->
	{:else if schema.layout === 'list' && schema.options}
		<div class="space-y-2">
			{#each schema.options as option}
				{@const text = getSubmitText(option)}
				{@const sel = isSelected(text)}
				<button
					type="button"
					disabled={submitted}
					on:click={() => handleOptionClick(option)}
					class="w-full rounded-xl px-4 py-2.5 text-left text-sm transition-colors
						{sel
						? 'bg-black/5 text-gray-900 dark:bg-white/5 dark:text-gray-100'
						: 'bg-gray-100/80 text-gray-600 hover:bg-black/5 dark:bg-gray-800 dark:text-gray-400 dark:hover:bg-white/5'}
						{submitted && !sel ? 'opacity-40' : ''}
						{submitted ? 'cursor-default' : 'cursor-pointer'}"
				>
					<span>{typeof option === 'string' ? option : option.label}</span>
					{#if typeof option !== 'string' && option.value}
						<span class="ml-2 text-xs opacity-50">PN: {option.value}</span>
					{/if}
				</button>
			{/each}
		</div>
	{/if}

	<!-- Footer: Confirm button for multi-select only, hidden once submitted -->
	{#if !submitted && schema.select_type === 'multi'}
		<div class="mt-4 flex items-center justify-end">
			<button
				type="button"
				disabled={selectedOptions.size === 0}
				on:click={handleConfirm}
				class="rounded-lg px-4 py-1.5 text-sm font-medium transition-colors
					{selectedOptions.size > 0
					? 'bg-gray-800 text-white hover:bg-gray-700 dark:bg-gray-200 dark:text-gray-900 dark:hover:bg-gray-300'
					: 'cursor-not-allowed bg-gray-100 text-gray-400 dark:bg-gray-800 dark:text-gray-600'}"
			>
				Confirm
			</button>
		</div>
	{/if}
</div>
