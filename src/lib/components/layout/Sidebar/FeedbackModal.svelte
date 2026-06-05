<script lang="ts">
	import { getContext, tick } from 'svelte';
	import { toast } from 'svelte-sonner';

	import { createUserSuggestion } from '$lib/apis/evaluations';

	import Modal from '$lib/components/common/Modal.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';
	import XMark from '$lib/components/icons/XMark.svelte';

	const i18n = getContext<any>('i18n');

	export let show = false;

	let content = '';
	let loading = false;
	let textareaElement: HTMLTextAreaElement | null = null;

	$: if (show) {
		focusTextarea();
	}

	const focusTextarea = async () => {
		await tick();
		textareaElement?.focus();
	};

	const submitHandler = async () => {
		const trimmedContent = content.trim();

		if (!trimmedContent) {
			toast.error($i18n.t('Please enter your feedback.'));
			return;
		}

		loading = true;

		const response = await createUserSuggestion(localStorage.token, {
			content: trimmedContent
		}).catch((error) => {
			toast.error(
				typeof error === 'string' && error ? error : $i18n.t('Failed to submit feedback')
			);
			loading = false;
			return null;
		});

		if (!response) {
			return;
		}

		toast.success($i18n.t('Feedback submitted successfully'));
		content = '';
		show = false;
		loading = false;
	};
</script>

<Modal
	size="md"
	bind:show
	containerClassName="p-4"
	className="overflow-hidden rounded-[28px] border border-[#e5e5e5] bg-white shadow-2xl dark:border-gray-800 dark:bg-gray-900"
>
	<div class="text-gray-700 dark:text-gray-100">
		<div
			class="flex items-center justify-between border-b border-[#f0f0f0] px-6 pt-5 pb-4 dark:border-gray-800"
		>
			<div class="text-[18px] font-semibold text-[#111] dark:text-gray-50">
				{$i18n.t('Feedback')}
			</div>
			<button
				class="flex size-8 items-center justify-center rounded-lg text-[#999] transition-all hover:bg-[#f0f0f0] hover:text-[#111] dark:text-gray-400 dark:hover:bg-gray-800 dark:hover:text-gray-100"
				aria-label={$i18n.t('Close')}
				type="button"
				on:click={() => {
					show = false;
				}}
			>
				<XMark className="size-5" />
			</button>
		</div>

		<form class="px-6 py-6" on:submit|preventDefault={submitHandler}>
			<div>
				<div class="mb-4">
					<!-- <div class="mb-1 text-[15px] font-semibold text-[#111] dark:text-gray-50">
						{$i18n.t('Send Feedback')}
					</div> -->
					<p class="text-[13px] leading-6 text-[#8b8b8b] dark:text-gray-400">
						{$i18n.t(
							'We love hearing from you! Share your thoughts, ideas, or report issues. Your feedback helps us build a better AI Data Hub for everyone.'
						)}
					</p>
				</div>

				<div
					class="rounded-[22px] border border-[#e5e5e5] bg-[#fafafa] transition-all dark:border-gray-800 dark:bg-gray-850/80"
				>
					<textarea
						bind:this={textareaElement}
						bind:value={content}
						class="min-h-[168px] w-full resize-none border-0 bg-transparent px-4 py-3 text-[14px] leading-6 text-[#111] outline-hidden placeholder:text-[#b8b8b8] dark:text-gray-100 dark:placeholder:text-gray-600"
						placeholder={$i18n.t(
							"Tell us what's on your mind... What do you like? What can we do better? Any bugs or feature requests? We're all ears!"
						)}
						disabled={loading}
					></textarea>
				</div>

				<div class="mt-3 flex items-center justify-between gap-3">
					<div class="text-[11px] text-[#b3b3b3] dark:text-gray-500">
						{$i18n.t('This feedback will be linked to your signed-in account.')}
					</div>
					<div class="shrink-0 text-[11px] tabular-nums text-[#b3b3b3] dark:text-gray-500">
						{content.trim().length}
					</div>
				</div>

				<button
					class="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-[#111] py-3 text-[13px] font-medium text-white transition-all hover:bg-[#2a2a2a] disabled:cursor-not-allowed disabled:bg-[#f0f0f0] disabled:text-[#999] dark:bg-white dark:text-black dark:hover:bg-gray-100 dark:disabled:bg-gray-800 dark:disabled:text-gray-500"
					type="submit"
					disabled={loading || !content.trim()}
				>
					{#if loading}
						<span class="mr-1">
							<Spinner />
						</span>
					{/if}
					{$i18n.t('Send Feedback')}
				</button>

				<p class="mt-3 text-center text-[11px] text-[#b8b8b8] dark:text-gray-500">
					{$i18n.t('We read every submission carefully.')}
				</p>
			</div>
		</form>
	</div>
</Modal>
