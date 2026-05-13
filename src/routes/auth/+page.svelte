<script lang="ts">
	import DOMPurify from 'dompurify';
	import { marked } from 'marked';

	import { toast } from 'svelte-sonner';

	import { onMount, getContext, tick } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';

	import { getBackendConfig } from '$lib/apis';
	import {
		ldapUserSignIn,
		getSessionUser,
		userSignIn,
		userSignUp,
		updateUserTimezone
	} from '$lib/apis/auths';

	import { WEBUI_API_BASE_URL, WEBUI_BASE_URL } from '$lib/constants';
	import { WEBUI_NAME, config, user, socket } from '$lib/stores';

	import { generateInitialsImage, canvasPixelTest, getUserTimezone } from '$lib/utils';

	import Spinner from '$lib/components/common/Spinner.svelte';
	import OnBoarding from '$lib/components/OnBoarding.svelte';
	import SensitiveInput from '$lib/components/common/SensitiveInput.svelte';
	import { redirect } from '@sveltejs/kit';

	const i18n = getContext('i18n');

	let loaded = false;

	let mode = $config?.features.enable_ldap ? 'ldap' : 'signin';

	let form = null;

	let name = '';
	let email = '';
	let password = '';
	let confirmPassword = '';

	let ldapUsername = '';

	let activeTab: 'itcode' | 'account' = 'account';

	const setSessionUser = async (sessionUser, redirectPath: string | null = null) => {
		if (sessionUser) {
			console.log(sessionUser);
			toast.success($i18n.t(`You're now logged in.`));
			if (sessionUser.token) {
				localStorage.token = sessionUser.token;
			}
			$socket.emit('user-join', { auth: { token: sessionUser.token } });
			await user.set(sessionUser);
			await config.set(await getBackendConfig());

			// Update user timezone
			const timezone = getUserTimezone();
			if (sessionUser.token && timezone) {
				updateUserTimezone(sessionUser.token, timezone);
			}

			if (!redirectPath) {
				redirectPath = $page.url.searchParams.get('redirect') || '/';
			}

			goto(redirectPath);
			localStorage.removeItem('redirectPath');
		}
	};

	const signInHandler = async () => {
		const sessionUser = await userSignIn(email, password).catch((error) => {
			toast.error(`${error}`);
			return null;
		});

		await setSessionUser(sessionUser);
	};

	const signUpHandler = async () => {
		if ($config?.features?.enable_signup_password_confirmation) {
			if (password !== confirmPassword) {
				toast.error($i18n.t('Passwords do not match.'));
				return;
			}
		}

		const sessionUser = await userSignUp(name, email, password, generateInitialsImage(name)).catch(
			(error) => {
				toast.error(`${error}`);
				return null;
			}
		);

		await setSessionUser(sessionUser);
	};

	const ldapSignInHandler = async () => {
		const sessionUser = await ldapUserSignIn(ldapUsername, password).catch((error) => {
			toast.error(`${error}`);
			return null;
		});
		await setSessionUser(sessionUser);
	};

	const submitHandler = async () => {
		if (mode === 'ldap') {
			await ldapSignInHandler();
		} else if (mode === 'signin') {
			await signInHandler();
		} else {
			await signUpHandler();
		}
	};

	const oauthCallbackHandler = async () => {
		// Get the value of the 'token' cookie
		function getCookie(name) {
			const match = document.cookie.match(
				new RegExp('(?:^|; )' + name.replace(/([.$?*|{}()[\]\\/+^])/g, '\\$1') + '=([^;]*)')
			);
			return match ? decodeURIComponent(match[1]) : null;
		}

		const token = getCookie('token');
		if (!token) {
			return;
		}

		const sessionUser = await getSessionUser(token).catch((error) => {
			toast.error(`${error}`);
			return null;
		});

		if (!sessionUser) {
			return;
		}

		localStorage.token = token;
		await setSessionUser(sessionUser, localStorage.getItem('redirectPath') || null);
	};

	let onboarding = false;

	async function setLogoImage() {
		await tick();
		const logo = document.getElementById('logo');

		if (logo) {
			const isDarkMode = document.documentElement.classList.contains('dark');

			if (isDarkMode) {
				const darkImage = new Image();
				darkImage.src = `${WEBUI_BASE_URL}/static/favicon-dark.png`;

				darkImage.onload = () => {
					logo.src = `${WEBUI_BASE_URL}/static/favicon-dark.png`;
					logo.style.filter = ''; // Ensure no inversion is applied if favicon-dark.png exists
				};

				darkImage.onerror = () => {
					logo.style.filter = 'invert(1)'; // Invert image if favicon-dark.png is missing
				};
			}
		}
	}

	onMount(async () => {
		const redirectPath = $page.url.searchParams.get('redirect');
		if ($user !== undefined) {
			goto(redirectPath || '/');
		} else {
			if (redirectPath) {
				localStorage.setItem('redirectPath', redirectPath);
			}
		}

		const error = $page.url.searchParams.get('error');
		if (error) {
			toast.error(error);
		}

		await oauthCallbackHandler();
		form = $page.url.searchParams.get('form');

		loaded = true;
		setLogoImage();

		if (($config?.features.auth_trusted_header ?? false) || $config?.features.auth === false) {
			await signInHandler();
		} else {
			onboarding = $config?.onboarding ?? false;
		}
	});
</script>

<svelte:head>
	<title>
		{`${$WEBUI_NAME}`}
	</title>
</svelte:head>

<OnBoarding
	bind:show={onboarding}
	getStartedHandler={() => {
		onboarding = false;
		mode = $config?.features.enable_ldap ? 'ldap' : 'signup';
	}}
/>

<div class="w-full h-screen max-h-[100dvh] relative" id="auth-page">
	<div class="w-full h-full absolute top-0 left-0 bg-white dark:bg-black"></div>

	<div class="w-full absolute top-0 left-0 right-0 h-8 drag-region" />

	{#if loaded}
		<div
			class="fixed bg-transparent min-h-screen w-full flex items-center justify-center font-primary z-50 text-[#111] dark:text-white"
			id="auth-container"
		>
			<div class="w-full max-w-[400px] px-6">
				{#if ($config?.features.auth_trusted_header ?? false) || $config?.features.auth === false}
					<div class="flex items-center justify-center gap-3 text-xl sm:text-2xl text-center font-medium">
						<div>
							{$i18n.t('Signing in to {{WEBUI_NAME}}', { WEBUI_NAME: $WEBUI_NAME })}
						</div>
						<div>
							<Spinner className="size-5" />
						</div>
					</div>
				{:else}
					<!-- Logo header -->
					<div class="flex items-center justify-center gap-2 mb-8">
						<div class="w-9 h-9 flex items-center justify-center">
							<img
								id="logo"
								crossorigin="anonymous"
								src="{WEBUI_BASE_URL}/static/lenovo-logo.png"
								class="w-full h-full object-contain"
								alt="{$WEBUI_NAME} logo"
							/>
						</div>
						<span class="text-lg font-semibold text-[#111] dark:text-white">{$WEBUI_NAME}</span>
					</div>

					<!-- Login tabs -->
					<div class="flex border-b border-[#e5e5e5] dark:border-gray-700 mb-8">
						<button
							type="button"
							on:click={() => { activeTab = 'itcode'; }}
							class="flex-1 pb-3 text-sm font-medium text-center transition-all cursor-pointer border-b-2 {activeTab === 'itcode' ? 'border-lenovo text-lenovo' : 'border-transparent text-[#999] dark:text-gray-500 hover:text-[#676767] dark:hover:text-gray-300'}"
						>
							{$i18n.t('IT Code Login')}
						</button>
						<button
							type="button"
							on:click={() => { activeTab = 'account'; }}
							class="flex-1 pb-3 text-sm font-medium text-center transition-all cursor-pointer border-b-2 {activeTab === 'account' ? 'border-lenovo text-lenovo' : 'border-transparent text-[#999] dark:text-gray-500 hover:text-[#676767] dark:hover:text-gray-300'}"
						>
							{$i18n.t('Account Login')}
						</button>
					</div>

					<!-- IT Code tab (disabled) -->
					{#if activeTab === 'itcode'}
						<div class="flex flex-col items-center min-h-[320px]">
							<div class="w-24 h-24 rounded-full bg-red-50 dark:bg-red-950/30 flex items-center justify-center mb-8">
								<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-10 text-lenovo">
									<path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75 11.25 15 15 9.75m-3-7.036A11.959 11.959 0 0 1 3.598 6 11.99 11.99 0 0 0 3 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285Z" />
								</svg>
							</div>

							<p class="text-[13px] text-[#999] dark:text-gray-500 text-center mb-8">
								{$i18n.t('Single sign-on with your Lenovo IT Code')}
							</p>

							<button
								disabled
								class="w-full flex items-center justify-center gap-2 py-3 rounded-2xl text-[15px] font-medium text-white bg-lenovo/40 cursor-not-allowed"
							>
								{$i18n.t('IT Code Login')}
								<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="size-4">
									<path stroke-linecap="round" stroke-linejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" />
								</svg>
							</button>

							<p class="mt-4 text-xs text-[#bbb] dark:text-gray-600">
								{$i18n.t('This feature is not yet available')}
							</p>
						</div>
					{/if}

					<!-- Account Login tab -->
					{#if activeTab === 'account'}
						<div class="flex flex-col min-h-[320px]">
							{#if $config?.onboarding ?? false}
								<h2 class="text-xl font-semibold text-[#111] dark:text-white text-center mb-1">
									{$i18n.t('Get started with {{WEBUI_NAME}}', { WEBUI_NAME: $WEBUI_NAME })}
								</h2>
								<p class="text-[13px] text-[#999] dark:text-gray-500 text-center mb-8">
									{$i18n.t('does not make any external connections, and your data stays securely on your locally hosted server.')}
								</p>
							{:else}
								<h2 class="text-xl font-semibold text-[#111] dark:text-white text-center mb-1">
									{mode === 'signup'
										? $i18n.t('Create your account')
										: $i18n.t('Welcome to {{WEBUI_NAME}}', { WEBUI_NAME: $WEBUI_NAME })}
								</h2>
								<p class="text-[13px] text-[#999] dark:text-gray-500 text-center mb-8">
									{mode === 'signup'
										? $i18n.t('Fill in your details to get started')
										: $i18n.t('Sign in with your email and password')}
								</p>
							{/if}

							{#if $config?.features.enable_login_form || form}
								<form
									class="flex flex-col"
									on:submit={(e) => {
										e.preventDefault();
										submitHandler();
									}}
								>
									<div class="space-y-4">
										{#if mode === 'signup'}
											<div>
												<label for="name" class="block text-[13px] text-[#676767] dark:text-gray-400 mb-1.5 font-medium">{$i18n.t('Name')}</label>
												<div class="relative">
													<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-[#bbb] dark:text-gray-600">
														<path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" />
													</svg>
													<input
														bind:value={name}
														type="text"
														id="name"
														class="w-full rounded-2xl border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 pl-10 pr-4 py-3 text-sm text-[#111] dark:text-white placeholder:text-[#bbb] dark:placeholder:text-gray-600 outline-none focus:border-[#d4d4d4] dark:focus:border-gray-600 focus:bg-white dark:focus:bg-gray-800 transition-all"
														autocomplete="name"
														placeholder={$i18n.t('Enter Your Full Name')}
														required
													/>
												</div>
											</div>
										{/if}

										{#if mode === 'ldap'}
											<div>
												<label for="username" class="block text-[13px] text-[#676767] dark:text-gray-400 mb-1.5 font-medium">{$i18n.t('Username')}</label>
												<div class="relative">
													<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-[#bbb] dark:text-gray-600">
														<path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" />
													</svg>
													<input
														bind:value={ldapUsername}
														type="text"
														class="w-full rounded-2xl border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 pl-10 pr-4 py-3 text-sm text-[#111] dark:text-white placeholder:text-[#bbb] dark:placeholder:text-gray-600 outline-none focus:border-[#d4d4d4] dark:focus:border-gray-600 focus:bg-white dark:focus:bg-gray-800 transition-all"
														autocomplete="username"
														name="username"
														id="username"
														placeholder={$i18n.t('Enter Your Username')}
														required
													/>
												</div>
											</div>
										{:else}
											<div>
												<label for="email" class="block text-[13px] text-[#676767] dark:text-gray-400 mb-1.5 font-medium">{$i18n.t('Email')}</label>
												<div class="relative">
													<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-[#bbb] dark:text-gray-600">
														<path stroke-linecap="round" stroke-linejoin="round" d="M21.75 6.75v10.5a2.25 2.25 0 0 1-2.25 2.25h-15a2.25 2.25 0 0 1-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0 0 19.5 4.5h-15a2.25 2.25 0 0 0-2.25 2.25m19.5 0v.243a2.25 2.25 0 0 1-1.07 1.916l-7.5 4.615a2.25 2.25 0 0 1-2.36 0L3.32 8.91a2.25 2.25 0 0 1-1.07-1.916V6.75" />
													</svg>
													<input
														bind:value={email}
														type="email"
														id="email"
														class="w-full rounded-2xl border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 pl-10 pr-4 py-3 text-sm text-[#111] dark:text-white placeholder:text-[#bbb] dark:placeholder:text-gray-600 outline-none focus:border-[#d4d4d4] dark:focus:border-gray-600 focus:bg-white dark:focus:bg-gray-800 transition-all"
														autocomplete="email"
														name="email"
														placeholder={$i18n.t('Enter Your Email')}
														required
													/>
												</div>
											</div>
										{/if}

										<div>
											<label for="password" class="block text-[13px] text-[#676767] dark:text-gray-400 mb-1.5 font-medium">{$i18n.t('Password')}</label>
											<div class="relative">
												<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-[#bbb] dark:text-gray-600 z-10 pointer-events-none">
													<path stroke-linecap="round" stroke-linejoin="round" d="M16.5 10.5V6.75a4.5 4.5 0 1 0-9 0v3.75m-.75 11.25h10.5a2.25 2.25 0 0 0 2.25-2.25v-6.75a2.25 2.25 0 0 0-2.25-2.25H6.75a2.25 2.25 0 0 0-2.25 2.25v6.75a2.25 2.25 0 0 0 2.25 2.25Z" />
												</svg>
												<SensitiveInput
													bind:value={password}
													type="password"
													id="password"
													outerClassName="flex w-full rounded-2xl border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 focus-within:border-[#d4d4d4] dark:focus-within:border-gray-600 focus-within:bg-white dark:focus-within:bg-gray-800 transition-all"
													inputClassName="w-full pl-10 pr-2 py-3 text-sm text-[#111] dark:text-white bg-transparent outline-hidden placeholder:text-[#bbb] dark:placeholder:text-gray-600"
													showButtonClassName="pr-3 flex items-center text-[#bbb] dark:text-gray-600 hover:text-[#676767] dark:hover:text-gray-400 transition bg-transparent"
													placeholder={$i18n.t('Enter Your Password')}
													autocomplete={mode === 'signup' ? 'new-password' : 'current-password'}
													name="password"
													screenReader={true}
													required
												/>
											</div>
										</div>

										{#if mode === 'signup' && $config?.features?.enable_signup_password_confirmation}
											<div>
												<label for="confirm-password" class="block text-[13px] text-[#676767] dark:text-gray-400 mb-1.5 font-medium">{$i18n.t('Confirm Password')}</label>
												<div class="relative">
													<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-[#bbb] dark:text-gray-600 z-10 pointer-events-none">
														<path stroke-linecap="round" stroke-linejoin="round" d="M16.5 10.5V6.75a4.5 4.5 0 1 0-9 0v3.75m-.75 11.25h10.5a2.25 2.25 0 0 0 2.25-2.25v-6.75a2.25 2.25 0 0 0-2.25-2.25H6.75a2.25 2.25 0 0 0-2.25 2.25v6.75a2.25 2.25 0 0 0 2.25 2.25Z" />
													</svg>
													<SensitiveInput
														bind:value={confirmPassword}
														type="password"
														id="confirm-password"
														outerClassName="flex w-full rounded-2xl border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 focus-within:border-[#d4d4d4] dark:focus-within:border-gray-600 focus-within:bg-white dark:focus-within:bg-gray-800 transition-all"
														inputClassName="w-full pl-10 pr-2 py-3 text-sm text-[#111] dark:text-white bg-transparent outline-hidden placeholder:text-[#bbb] dark:placeholder:text-gray-600"
														showButtonClassName="pr-3 flex items-center text-[#bbb] dark:text-gray-600 hover:text-[#676767] dark:hover:text-gray-400 transition bg-transparent"
														placeholder={$i18n.t('Confirm Your Password')}
														autocomplete="new-password"
														name="confirm-password"
														required
													/>
												</div>
											</div>
										{/if}
									</div>

									<button
										class="w-full py-3 rounded-2xl text-[15px] font-medium text-white bg-[#111] hover:bg-[#333] dark:bg-white dark:text-[#111] dark:hover:bg-gray-200 transition-all mt-6"
										type="submit"
									>
										{mode === 'signin'
											? $i18n.t('Sign in')
											: ($config?.onboarding ?? false)
												? $i18n.t('Create Admin Account')
												: $i18n.t('Create Account')}
									</button>

									{#if $config?.features.enable_signup && !($config?.onboarding ?? false)}
										<div class="mt-4 text-sm text-center text-[#676767] dark:text-gray-400">
											{mode === 'signin'
												? $i18n.t("Don't have an account?")
												: $i18n.t('Already have an account?')}

											<button
												class="font-medium text-[#111] dark:text-white underline"
												type="button"
												on:click={() => {
													if (mode === 'signin') {
														mode = 'signup';
													} else {
														mode = 'signin';
													}
												}}
											>
												{mode === 'signin' ? $i18n.t('Sign up') : $i18n.t('Sign in')}
											</button>
										</div>
									{/if}
								</form>
							{/if}

							<!-- OAuth providers -->
							{#if Object.keys($config?.oauth?.providers ?? {}).length > 0}
								<div class="inline-flex items-center justify-center w-full">
									<hr class="w-32 h-px my-5 border-0 bg-[#e5e5e5] dark:bg-gray-700" />
									{#if $config?.features.enable_login_form || form}
										<span class="px-3 text-sm font-medium text-[#999] dark:text-gray-500 bg-transparent">{$i18n.t('or')}</span>
									{/if}
									<hr class="w-32 h-px my-5 border-0 bg-[#e5e5e5] dark:bg-gray-700" />
								</div>
								<div class="flex flex-col space-y-2">
									{#if $config?.oauth?.providers?.google}
										<button
											class="flex justify-center items-center border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 hover:bg-[#f0f0f0] dark:hover:bg-gray-800 text-[#111] dark:text-gray-300 transition w-full rounded-2xl font-medium text-sm py-2.5"
											on:click={() => { window.location.href = `${WEBUI_BASE_URL}/oauth/google/login`; }}
										>
											<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" class="size-5 mr-3" aria-hidden="true">
												<path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
												<path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
												<path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
												<path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
											</svg>
											<span>{$i18n.t('Continue with {{provider}}', { provider: 'Google' })}</span>
										</button>
									{/if}
									{#if $config?.oauth?.providers?.microsoft}
										<button
											class="flex justify-center items-center border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 hover:bg-[#f0f0f0] dark:hover:bg-gray-800 text-[#111] dark:text-gray-300 transition w-full rounded-2xl font-medium text-sm py-2.5"
											on:click={() => { window.location.href = `${WEBUI_BASE_URL}/oauth/microsoft/login`; }}
										>
											<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 21 21" class="size-5 mr-3" aria-hidden="true">
												<rect x="1" y="1" width="9" height="9" fill="#f25022" /><rect x="1" y="11" width="9" height="9" fill="#00a4ef" /><rect x="11" y="1" width="9" height="9" fill="#7fba00" /><rect x="11" y="11" width="9" height="9" fill="#ffb900" />
											</svg>
											<span>{$i18n.t('Continue with {{provider}}', { provider: 'Microsoft' })}</span>
										</button>
									{/if}
									{#if $config?.oauth?.providers?.github}
										<button
											class="flex justify-center items-center border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 hover:bg-[#f0f0f0] dark:hover:bg-gray-800 text-[#111] dark:text-gray-300 transition w-full rounded-2xl font-medium text-sm py-2.5"
											on:click={() => { window.location.href = `${WEBUI_BASE_URL}/oauth/github/login`; }}
										>
											<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" class="size-5 mr-3" aria-hidden="true">
												<path fill="currentColor" d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.92 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57C20.565 21.795 24 17.31 24 12c0-6.63-5.37-12-12-12z" />
											</svg>
											<span>{$i18n.t('Continue with {{provider}}', { provider: 'GitHub' })}</span>
										</button>
									{/if}
									{#if $config?.oauth?.providers?.oidc}
										<button
											class="flex justify-center items-center border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 hover:bg-[#f0f0f0] dark:hover:bg-gray-800 text-[#111] dark:text-gray-300 transition w-full rounded-2xl font-medium text-sm py-2.5"
											on:click={() => { window.location.href = `${WEBUI_BASE_URL}/oauth/oidc/login`; }}
										>
											<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-5 mr-3" aria-hidden="true">
												<path stroke-linecap="round" stroke-linejoin="round" d="M15.75 5.25a3 3 0 0 1 3 3m3 0a6 6 0 0 1-7.029 5.912c-.563-.097-1.159.026-1.563.43L10.5 17.25H8.25v2.25H6v2.25H2.25v-2.818c0-.597.237-1.17.659-1.591l6.499-6.499c.404-.404.527-1 .43-1.563A6 6 0 1 1 21.75 8.25Z" />
											</svg>
											<span>{$i18n.t('Continue with {{provider}}', { provider: $config?.oauth?.providers?.oidc ?? 'SSO' })}</span>
										</button>
									{/if}
									{#if $config?.oauth?.providers?.feishu}
										<button
											class="flex justify-center items-center border border-[#e5e5e5] dark:border-gray-700 bg-[#fafafa] dark:bg-gray-900 hover:bg-[#f0f0f0] dark:hover:bg-gray-800 text-[#111] dark:text-gray-300 transition w-full rounded-2xl font-medium text-sm py-2.5"
											on:click={() => { window.location.href = `${WEBUI_BASE_URL}/oauth/feishu/login`; }}
										>
											<span>{$i18n.t('Continue with {{provider}}', { provider: 'Feishu' })}</span>
										</button>
									{/if}
								</div>
							{/if}

							{#if $config?.features.enable_ldap && $config?.features.enable_login_form}
								<div class="mt-4">
									<button
										class="flex justify-center items-center text-xs w-full text-center text-[#999] dark:text-gray-500 underline hover:text-[#111] dark:hover:text-white transition-colors"
										type="button"
										on:click={() => {
											if (mode === 'ldap')
												mode = ($config?.onboarding ?? false) ? 'signup' : 'signin';
											else mode = 'ldap';
										}}
									>
										<span>{mode === 'ldap' ? $i18n.t('Continue with Email') : $i18n.t('Continue with LDAP')}</span>
									</button>
								</div>
							{/if}
						</div>
					{/if}

					{#if $config?.metadata?.login_footer}
						<div class="max-w-[400px] mx-auto mt-6">
							<div class="text-[0.7rem] text-[#999] dark:text-gray-500 marked text-center">
								{@html DOMPurify.sanitize(marked($config?.metadata?.login_footer))}
							</div>
						</div>
					{/if}
				{/if}
			</div>
		</div>
	{/if}
</div>
