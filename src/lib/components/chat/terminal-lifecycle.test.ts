import { describe, expect, test } from 'vitest';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, '../../../..');

const readSource = (path: string) => readFile(resolve(repoRoot, path), 'utf-8');

describe('terminal frontend lifecycle source guards', () => {
	test('FileNav registers mount cleanup synchronously', async () => {
		const source = await readSource('src/lib/components/chat/FileNav.svelte');

		expect(source).not.toContain('onMount(async');
	});

	test('terminal preview signals are not re-emitted by delayed timeouts', async () => {
		const [utilsSource, markdownSource] = await Promise.all([
			readSource('src/lib/utils/index.ts'),
			readSource('src/lib/components/chat/Messages/Markdown/MarkdownInlineTokens.svelte')
		]);

		expect(utilsSource).not.toMatch(
			/setTimeout\(\s*\(\)\s*=>\s*\{\s*stores\.showFileNavPath\.set/s
		);
		expect(markdownSource).not.toMatch(/setTimeout\(\s*\(\)\s*=>\s*\{\s*showFileNavPath\.set/s);
	});
});
