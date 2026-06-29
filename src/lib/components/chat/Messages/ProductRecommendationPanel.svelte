<script lang="ts">
	import { getContext } from 'svelte';

	interface Feature {
		label: string;
		text: string;
	}

	interface ProductItem {
		badge?: string;
		title: string;
		pn: string;
		price?: string;
		desc?: string;
		features?: Feature[];
		tags?: string[];
	}

	interface ProductRecommendationSchema {
		title?: string;
		intro?: string;
		lang?: string;
		products: ProductItem[];
		summary?: string;
	}

	export let schema: ProductRecommendationSchema;
	export let onSelect: (text: string) => void = () => {};

	const menuSelectHandler = getContext<((text: string) => void) | undefined>('menuSelectHandler');
	const submit = (text: string) => (menuSelectHandler ?? onSelect)(text);

	$: products = schema?.products ?? [];
	$: lang = schema?.lang ?? 'en';

	function getFollowUp(product: ProductItem): string {
		const label = `${product.title} (PN: ${product.pn})`;
		return lang === 'zh' ? `请帮我介绍一下${label}` : `Please introduce ${label}`;
	}

	let track: HTMLElement;
	function scrollLeft() { track?.scrollBy({ left: -272, behavior: 'smooth' }); }
	function scrollRight() { track?.scrollBy({ left: 272, behavior: 'smooth' }); }

	let copiedPn = '';
	function copyPn(pn: string) {
		navigator.clipboard.writeText(pn).then(() => {
			copiedPn = pn;
			setTimeout(() => { copiedPn = ''; }, 1500);
		});
	}
</script>

<div class="my-2 w-full max-w-[56rem]">
	{#if schema?.intro}
		<p class="mb-3 text-sm text-gray-600 dark:text-gray-400">{schema.intro}</p>
	{/if}

	<div class="relative px-4">
		<div
			bind:this={track}
			class="flex gap-3 overflow-x-auto scroll-smooth snap-x pb-3"
			style="scrollbar-width: none; -ms-overflow-style: none;"
		>
			{#each products as product (product.pn)}
				<!-- svelte-ignore a11y-no-static-element-interactions -->
				<div
					role="button"
					tabindex="0"
					on:click={() => submit(getFollowUp(product))}
					on:keydown={(e) => e.key === 'Enter' && submit(getFollowUp(product))}
					class="relative flex-none w-[260px] snap-start rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 p-4 flex flex-col overflow-hidden transition-colors hover:border-gray-400 dark:hover:border-gray-500 group cursor-pointer"
				>
					<!-- Image placeholder -->
					<div class="w-full h-[120px] bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-100 dark:border-gray-700 flex items-center justify-center mb-3 shrink-0">
						<span class="text-[11px] text-gray-400 tracking-wide">[ product image ]</span>
					</div>

					<!-- Badge -->
					{#if product.badge}
						<span class="text-[10px] font-semibold uppercase tracking-wide bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400 px-2 py-0.5 rounded mb-2 w-fit">{product.badge}</span>
					{/if}

					<!-- Title -->
					<div class="text-[14px] font-semibold text-gray-900 dark:text-gray-100 leading-snug mb-1 line-clamp-2">{product.title}</div>

					<!-- PN row -->
					<div class="flex items-center gap-1.5 mb-2">
						<span class="text-[12px] text-gray-400 font-mono">{product.pn}</span>
						<button
							type="button"
							on:click|stopPropagation={() => copyPn(product.pn)}
							title="Copy PN"
							class="text-gray-300 hover:text-gray-600 dark:hover:text-gray-300 transition-colors rounded p-0.5 shrink-0"
						>
							{#if copiedPn === product.pn}
								<svg class="w-3 h-3 text-green-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
							{:else}
								<svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
							{/if}
						</button>
					</div>

					<!-- Price -->
					{#if product.price}
						<div class="text-[16px] font-semibold text-gray-900 dark:text-gray-100 mb-2">{product.price}</div>
					{/if}

					<!-- Desc -->
					{#if product.desc}
						<div class="text-[13px] text-gray-500 dark:text-gray-400 leading-snug mb-2 line-clamp-2">{product.desc}</div>
					{/if}

					<!-- Features -->
					{#if product.features?.length}
						<div class="text-[13px] text-gray-700 dark:text-gray-300 leading-snug mb-2 line-clamp-2">
							{#each product.features as f}
								<div><span class="font-semibold">· {f.label} — </span>{f.text}</div>
							{/each}
						</div>
					{/if}

					<!-- Tags -->
					{#if product.tags?.length}
						<div class="flex flex-wrap gap-1.5 mt-auto pt-2 border-t border-gray-100 dark:border-gray-800">
							{#each product.tags as tag}
								<span class="text-[11px] text-gray-400 bg-gray-50 dark:bg-gray-800 px-2 py-0.5 rounded">{tag}</span>
							{/each}
						</div>
					{/if}

					<!-- Hover overlay -->
					<div class="absolute inset-0 bg-gray-900/75 backdrop-blur-sm flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity rounded-xl pointer-events-none">
						<div class="flex flex-col items-center gap-2 text-white text-[14px] font-medium px-5 text-center">
							<span>Click to learn more about this product</span>
							<span class="text-xl opacity-80">→</span>
						</div>
					</div>
				</div>
			{/each}
		</div>

		<!-- Scroll arrows -->
		{#if products.length > 1}
			<button
				type="button"
				on:click={scrollLeft}
				class="absolute left-[-8px] top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-600 flex items-center justify-center text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 hover:border-gray-400 dark:hover:border-gray-400 transition-all z-10 text-lg leading-none"
			>‹</button>
			<button
				type="button"
				on:click={scrollRight}
				class="absolute right-[-8px] top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-600 flex items-center justify-center text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 hover:border-gray-400 dark:hover:border-gray-400 transition-all z-10 text-lg leading-none"
			>›</button>
		{/if}
	</div>

	{#if schema?.summary}
		<p class="mt-3 text-[13px] text-gray-500 dark:text-gray-400 px-4">{schema.summary}</p>
	{/if}
</div>
