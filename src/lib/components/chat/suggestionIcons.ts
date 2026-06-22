import Funnel from '$lib/components/icons/Funnel.svelte';
import ListBullet from '$lib/components/icons/ListBullet.svelte';
import ChartBar from '$lib/components/icons/ChartBar.svelte';
import QuestionMarkCircle from '$lib/components/icons/QuestionMarkCircle.svelte';
import Sparkles from '$lib/components/icons/Sparkles.svelte';
import LightBulb from '$lib/components/icons/LightBulb.svelte';
import DocumentChartBar from '$lib/components/icons/DocumentChartBar.svelte';
import ChatBubble from '$lib/components/icons/ChatBubble.svelte';
import Database from '$lib/components/icons/Database.svelte';
import Cube from '$lib/components/icons/Cube.svelte';
import Code from '$lib/components/icons/Code.svelte';
import GlobeAlt from '$lib/components/icons/GlobeAlt.svelte';
import Wrench from '$lib/components/icons/Wrench.svelte';
import Bolt from '$lib/components/icons/Bolt.svelte';

export const SUGGESTION_ICONS: Record<string, any> = {
	Funnel,
	ListBullet,
	ChartBar,
	QuestionMarkCircle,
	Sparkles,
	LightBulb,
	DocumentChartBar,
	ChatBubble,
	Database,
	Cube,
	Code,
	GlobeAlt,
	Wrench,
	Bolt
};

export const SUGGESTION_ICON_NAMES = Object.keys(SUGGESTION_ICONS);

export const getSuggestionIcon = (name: string) => SUGGESTION_ICONS[name] ?? Funnel;
