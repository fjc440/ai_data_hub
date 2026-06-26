<script lang="ts">
	import ImagePreview from '$lib/components/common/ImagePreview.svelte';
	import { safeImageUrl } from '$lib/utils/safeImageUrl';
	import { WEBUI_BASE_URL } from '$lib/constants';

	interface GalleryItem {
		image_url: string;
		pn?: string;
		product?: string;
	}

	interface GalleryReference {
		label: string;
		url: string;
	}

	interface ProductGallerySchema {
		title: string;
		items: GalleryItem[];
		references?: GalleryReference[];
	}

	export let schema: ProductGallerySchema;

	$: items = schema?.items ?? [];
	$: references = schema?.references ?? [];
	// 1 image: side-by-side tiled layout, no horizontal scroll. 2+ images: gallery.
	$: tileMode = items.length <= 1;

	const resolveSrc = (url: string) =>
		safeImageUrl(url?.startsWith('/') ? `${WEBUI_BASE_URL}${url}` : url);

	let showPreview = false;
	let previewSrc = '';
	let previewAlt = '';

	const openPreview = (item: GalleryItem) => {
		previewSrc = resolveSrc(item.image_url);
		previewAlt = item.product || item.pn || 'Product image';
		showPreview = true;
	};
</script>

<ImagePreview bind:show={showPreview} src={previewSrc} alt={previewAlt} />

<div
	class="my-2 w-full max-w-[56rem] rounded-[28px] border border-[#e5e5e5] bg-white px-6 pb-6 pt-6 shadow-[0_1px_0_rgba(17,17,17,0.02)] dark:border-gray-800 dark:bg-gray-900"
>
	<div class="mb-3">
		<h3 class="text-[14px] font-semibold text-[#111] dark:text-gray-100">{schema.title}</h3>
	</div>

	{#if items.length > 0}
		<div
			class={tileMode
				? 'flex flex-wrap gap-3'
				: '-mx-1 flex snap-x gap-3 overflow-x-auto px-1 pb-2'}
		>
			{#each items as item, idx (item.image_url + idx)}
				<div
					class={`flex flex-col overflow-hidden rounded-[18px] border border-[#e5e5e5] bg-[#fafafa] dark:border-gray-700 dark:bg-gray-850/50 ${
						tileMode ? 'min-w-0 max-w-[280px] flex-1' : 'w-[180px] shrink-0 snap-start'
					}`}
				>
					<button
						type="button"
						on:click={() => openPreview(item)}
						aria-label="查看大图"
						class="flex aspect-square cursor-zoom-in items-center justify-center bg-white outline-hidden focus:outline-hidden dark:bg-gray-900"
					>
						<img
							src={resolveSrc(item.image_url)}
							alt={item.product || item.pn || 'Product image'}
							loading="lazy"
							draggable="false"
							class="h-full w-full object-contain"
						/>
					</button>
					{#if item.pn}
						<div
							class="truncate px-3 py-2 text-center text-[12px] text-[#9b9b9b] dark:text-gray-500"
							title={item.pn}
						>
							PN: {item.pn}
						</div>
					{/if}
				</div>
			{/each}
		</div>
	{/if}

	{#if references.length > 0}
		<div class="mt-4 border-t border-[#f0f0f0] pt-3 dark:border-gray-800">
			<div class="flex flex-wrap gap-x-4 gap-y-1.5">
				{#each references as ref (ref.url)}
					<a
						href={ref.url}
						target="_blank"
						rel="noopener noreferrer"
						class="text-[12px] text-[#676767] underline hover:text-[#111] dark:text-gray-400 dark:hover:text-gray-100"
					>
						{ref.label}
					</a>
				{/each}
			</div>
		</div>
	{/if}
</div>
