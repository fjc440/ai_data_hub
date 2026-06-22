<script lang="ts">
	import { getContext } from 'svelte';
	import { SUGGESTION_ICON_NAMES, getSuggestionIcon } from '$lib/components/chat/suggestionIcons';

	const i18n = getContext('i18n');

	export let categories: any[] = [];

	// Ensure each category/suggestion has the expected bilingual shape.
	const normalize = () => {
		categories = (categories ?? []).map((c) => ({
			icon: c?.icon ?? 'Funnel',
			label: { en: c?.label?.en ?? '', zh: c?.label?.zh ?? '' },
			guide: { en: c?.guide?.en ?? '', zh: c?.guide?.zh ?? '' },
			suggestions: (c?.suggestions ?? []).map((s: any) => ({
				en: s?.en ?? '',
				zh: s?.zh ?? ''
			}))
		}));
	};
	normalize();

	const addCategory = () => {
		categories = [
			...categories,
			{
				icon: 'Funnel',
				label: { en: '', zh: '' },
				guide: { en: '', zh: '' },
				suggestions: [{ en: '', zh: '' }]
			}
		];
	};

	const removeCategory = (idx: number) => {
		categories = categories.filter((_, i) => i !== idx);
	};

	const addSuggestion = (catIdx: number) => {
		categories[catIdx].suggestions = [...categories[catIdx].suggestions, { en: '', zh: '' }];
		categories = categories;
	};

	const removeSuggestion = (catIdx: number, sIdx: number) => {
		categories[catIdx].suggestions = categories[catIdx].suggestions.filter(
			(_: any, i: number) => i !== sIdx
		);
		categories = categories;
	};
</script>

<div class="flex flex-col gap-3">
	{#each categories as category, catIdx}
		<div class="rounded-xl border border-gray-100 dark:border-gray-850 p-3 flex flex-col gap-2">
			<div class="flex items-center gap-2">
				<select
					class="rounded-lg py-1.5 px-2 text-sm bg-gray-50 dark:text-gray-300 dark:bg-gray-850 outline-hidden"
					bind:value={category.icon}
				>
					{#each SUGGESTION_ICON_NAMES as name}
						<option value={name}>{name}</option>
					{/each}
				</select>
				<svelte:component this={getSuggestionIcon(category.icon)} className="size-4 shrink-0" />
				<div class="flex-1"></div>
				<button
					type="button"
					class="text-xs text-red-500 hover:text-red-600"
					on:click={() => removeCategory(catIdx)}
				>
					{$i18n.t('Delete')}
				</button>
			</div>

			<div class="flex gap-2">
				<input
					class="flex-1 rounded-lg py-1.5 px-2 text-sm bg-gray-50 dark:bg-gray-850 outline-hidden"
					placeholder="Label (EN)"
					bind:value={category.label.en}
				/>
				<input
					class="flex-1 rounded-lg py-1.5 px-2 text-sm bg-gray-50 dark:bg-gray-850 outline-hidden"
					placeholder="标题 (中)"
					bind:value={category.label.zh}
				/>
			</div>

			<div class="flex gap-2">
				<input
					class="flex-1 rounded-lg py-1.5 px-2 text-sm bg-gray-50 dark:bg-gray-850 outline-hidden"
					placeholder="Guide (EN)"
					bind:value={category.guide.en}
				/>
				<input
					class="flex-1 rounded-lg py-1.5 px-2 text-sm bg-gray-50 dark:bg-gray-850 outline-hidden"
					placeholder="引导语 (中)"
					bind:value={category.guide.zh}
				/>
			</div>

			<div class="flex flex-col gap-1.5 pl-2 border-l border-gray-100 dark:border-gray-850">
				{#each category.suggestions as suggestion, sIdx}
					<div class="flex gap-2 items-center">
						<input
							class="flex-1 rounded-lg py-1.5 px-2 text-sm bg-gray-50 dark:bg-gray-850 outline-hidden"
							placeholder="Question (EN)"
							bind:value={suggestion.en}
						/>
						<input
							class="flex-1 rounded-lg py-1.5 px-2 text-sm bg-gray-50 dark:bg-gray-850 outline-hidden"
							placeholder="问题 (中)"
							bind:value={suggestion.zh}
						/>
						<button
							type="button"
							class="text-xs text-red-500 hover:text-red-600 shrink-0"
							on:click={() => removeSuggestion(catIdx, sIdx)}
						>
							{$i18n.t('Delete')}
						</button>
					</div>
				{/each}
				<button
					type="button"
					class="text-xs text-left text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
					on:click={() => addSuggestion(catIdx)}
				>
					+ {$i18n.t('Add')}
				</button>
			</div>
		</div>
	{/each}

	<button
		type="button"
		class="text-sm text-left text-gray-600 hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-200"
		on:click={addCategory}
	>
		+ {$i18n.t('Add')}
	</button>
</div>
