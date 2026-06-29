<script lang="ts">
	import { getContext } from 'svelte';

	interface RecommendItem {
		pn: string;
		product: string;
		price: string;
		image_url: string;
		badge: string;
		tags: string[];
	}

	interface ProductRecommendSchema {
		type: string;
		title: string;
		items: RecommendItem[];
	}

	export let schema: ProductRecommendSchema;
	export let onSelect: (text: string) => void = () => {};

	const menuSelectHandler = getContext<((text: string) => void) | undefined>('menuSelectHandler');
	const submit = (text: string) => (menuSelectHandler ?? onSelect)(text);

	const _restoredText = getContext<string | null>('menuSubmittedText') ?? null;
	let submittedText: string | null = _restoredText;
	let trackEl: HTMLDivElement;

	$: items = schema?.items ?? [];
	$: submitted = submittedText !== null;

	function handleClick(item: RecommendItem) {
		if (submitted) return;
		const text =
			item.product && item.pn
				? `请帮我介绍一下${item.product} (PN: ${item.pn})`
				: item.product || item.pn;
		submittedText = text;
		submit(text);
	}

	function scrollBy(delta: number) {
		trackEl?.scrollBy({ left: delta, behavior: 'smooth' });
	}
</script>

<!-- 无外框，直接渲染轮播 -->
<div class="my-2 w-full">
	{#if schema.title}
		<h3 class="mb-3 text-[14px] font-semibold text-[#111] dark:text-gray-100">{schema.title}</h3>
	{/if}

	{#if items.length > 0}
		<div class="relative">
			<!-- 左箭头 -->
			<button
				type="button"
				on:click={() => scrollBy(-232)}
				class="absolute left-[-16px] top-[70px] z-10 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-full border border-[#e5e7eb] bg-white text-[16px] text-[#9ca3af] transition-all hover:border-[#d1d5db] hover:text-[#1a1a1a] dark:border-gray-700 dark:bg-gray-800 dark:text-gray-500"
				aria-label="scroll left"
			>‹</button>

			<div
				bind:this={trackEl}
				class="flex snap-x gap-3 overflow-x-auto pb-3 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
				style="scroll-snap-type: x mandatory;"
			>
				{#each items as item, idx (item.pn + idx)}
					{@const isSelected = submittedText !== null && submittedText.includes(item.pn)}
					<!-- svelte-ignore a11y-interactive-supports-focus -->
					<div
						class={`group/card relative flex w-[220px] shrink-0 snap-start flex-col overflow-hidden rounded-xl border border-[#e5e7eb] bg-white transition-all dark:border-gray-700 dark:bg-gray-850/50 ${
							submitted && !isSelected ? 'pointer-events-none opacity-40' : ''
						} ${submitted ? '' : 'cursor-pointer hover:border-[#d1d5db]'}`}
						role="button"
						on:click={() => handleClick(item)}
						on:keydown={(e) => e.key === 'Enter' && handleClick(item)}
					>
						<!-- 图片区 -->
						<div
							class="flex h-[140px] items-center justify-center border-b border-[#e5e7eb] bg-[#fafafa] dark:border-gray-700 dark:bg-gray-800"
						>
							{#if item.image_url}
								<img
									src={item.image_url}
									alt={item.product}
									loading="lazy"
									draggable="false"
									class="h-full w-full object-contain"
								/>
							{:else}
								<span class="text-[11px] tracking-[0.04em] text-[#9ca3af]"
									>[ product image ]</span
								>
							{/if}
						</div>

						<!-- 卡体：标题 → PN → 价格 → [divider] → tags -->
						<div class="flex flex-1 flex-col p-3">
							<div
								class="mb-1.5 line-clamp-2 text-[14px] font-semibold leading-[1.4] text-[#1a1a1a] dark:text-gray-100"
							>
								{item.product}
							</div>
							<div class="mb-2 flex items-center gap-1.5">
								<span class="font-mono text-[12px] text-[#6b7280] dark:text-gray-400"
									>{item.pn}</span
								>
								<button
									type="button"
									on:click|stopPropagation={() => navigator.clipboard.writeText(item.pn)}
									class="rounded p-0.5 text-[#9ca3af] hover:bg-[#f4f4f5] hover:text-[#1a1a1a] dark:hover:bg-gray-700"
									title="Copy PN"
								>
									<svg
										class="h-3 w-3"
										viewBox="0 0 24 24"
										fill="none"
										stroke="currentColor"
										stroke-width="2"
										stroke-linecap="round"
										stroke-linejoin="round"
									>
										<rect x="9" y="9" width="13" height="13" rx="2" /><path
											d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"
										/>
									</svg>
								</button>
							</div>
							{#if item.price}
								<div class="mb-0 text-[17px] font-bold text-[#1a1a1a] dark:text-gray-100">
									${item.price}
								</div>
							{/if}
							{#if item.tags.length > 0}
								<div
									class="mt-auto flex flex-wrap gap-1.5 border-t border-[#e5e7eb] pt-2 dark:border-gray-700"
								>
									{#each item.tags as tag}
										<span
											class="rounded bg-[#f4f4f5] px-2 py-0.5 text-[11px] text-[#6b7280] dark:bg-gray-700 dark:text-gray-400"
											>{tag.length > 28 ? tag.slice(0, 26) + '…' : tag}</span
										>
									{/each}
								</div>
							{/if}
						</div>

						<!-- Hover overlay（group/card 命名，只影响本卡） -->
						{#if !submitted}
							<div
								class="pointer-events-none absolute inset-0 flex items-center justify-center rounded-xl bg-[rgba(26,26,26,0.78)] text-center text-[14px] font-medium leading-[1.5] text-white opacity-0 backdrop-blur-[2px] transition-opacity duration-[180ms] group-hover/card:opacity-100"
							>
								<div class="flex flex-col items-center gap-2">
									<span>Click to learn more</span>
									<span class="text-[20px] opacity-85">→</span>
								</div>
							</div>
						{/if}
					</div>
				{/each}
			</div>

			<!-- 右箭头 -->
			<button
				type="button"
				on:click={() => scrollBy(232)}
				class="absolute right-[-16px] top-[70px] z-10 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-full border border-[#e5e7eb] bg-white text-[16px] text-[#9ca3af] transition-all hover:border-[#d1d5db] hover:text-[#1a1a1a] dark:border-gray-700 dark:bg-gray-800 dark:text-gray-500"
				aria-label="scroll right"
			>›</button>
		</div>
	{/if}
</div>
