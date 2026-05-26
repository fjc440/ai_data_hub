<script lang="ts">
	/** Display name — first character shown as initial */
	export let name: string = '';

	/** Tailwind size class, e.g. "size-7" or "size-10" */
	export let size: string = 'size-7';

	/** Font size class, e.g. "text-[11px]" or "text-sm" */
	export let textSize: string = 'text-[11px]';

	$: initial = (name ?? '').trim().charAt(0).toUpperCase();
</script>

<div
	class="{size} rounded-full bg-[#111] dark:bg-white text-white dark:text-[#111] {textSize} font-bold flex items-center justify-center shrink-0 select-none"
>
	{initial}
</div>
