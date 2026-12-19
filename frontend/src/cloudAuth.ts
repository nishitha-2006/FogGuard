const domain = (import.meta.env.VITE_COGNITO_DOMAIN || '').replace(/\/+$/, '')
const clientId = import.meta.env.VITE_COGNITO_CLIENT_ID || ''
const callback = import.meta.env.VITE_COGNITO_REDIRECT_URI || new URL('/assistant', window.location.origin).href
const sessionKey = 'fogguard.cloud.session'
const transactionKey = 'fogguard.cloud.pkce'

export const loginConfigured = Boolean(domain && clientId)

export type CloudSession = {
  accessToken: string
  identityToken: string
  expiresAt: number
}

function random() {
  const bytes = crypto.getRandomValues(new Uint8Array(32))
  return base64url(bytes)
}

function base64url(bytes: Uint8Array) {
  return btoa(String.fromCharCode(...bytes)).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '')
}

export function currentSession(): CloudSession | null {
  try {
    const session = JSON.parse(sessionStorage.getItem(sessionKey) || 'null') as CloudSession | null
    if (session?.accessToken && session.identityToken && session.expiresAt > Date.now() + 10000) return session
  } catch {
    // A truncated or expired browser session is treated as signed out.
  }
  sessionStorage.removeItem(sessionKey)
  return null
}

export async function signIn() {
  if (!loginConfigured) throw new Error('Cognito sign-in is not configured in this frontend.')
  if (new URL(callback).origin !== window.location.origin) throw new Error('Open ' + new URL(callback).origin + ' to start sign-in.')
  const verifier = random()
  const state = random()
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier))
  sessionStorage.setItem(transactionKey, JSON.stringify({ verifier, state }))
  const params = new URLSearchParams({
    client_id: clientId, response_type: 'code', scope: 'openid email', redirect_uri: callback, state,
    code_challenge_method: 'S256', code_challenge: base64url(new Uint8Array(bytes)),
  })
  window.location.assign(domain + '/oauth2/authorize?' + params.toString())
}

async function exchangeCallback(): Promise<CloudSession | null> {
  const url = new URL(window.location.href)
  const code = url.searchParams.get('code')
  const oauthError = url.searchParams.get('error')
  if (!code && !oauthError) return currentSession()
  const receivedState = url.searchParams.get('state')
  for (const key of ['code', 'state', 'error', 'error_description']) url.searchParams.delete(key)
  history.replaceState(history.state, '', url)
  const transaction = JSON.parse(sessionStorage.getItem(transactionKey) || 'null') as {
    state: string; verifier: string
  } | null
  sessionStorage.removeItem(transactionKey)
  if (!loginConfigured || !transaction || !receivedState || receivedState !== transaction.state) {
    throw new Error('Sign-in validation expired. Start sign-in again.')
  }
  if (oauthError || !code) throw new Error('Cognito sign-in was not completed.')
  const response = await fetch(domain + '/oauth2/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      grant_type: 'authorization_code', client_id: clientId, redirect_uri: callback,
      code, code_verifier: transaction.verifier,
    }),
  })
  if (!response.ok) throw new Error('Cognito could not complete sign-in. Start again.')
  const token = await response.json()
  if (typeof token.access_token !== 'string' || typeof token.id_token !== 'string' || !Number.isFinite(token.expires_in)) {
    throw new Error('Cognito returned an invalid session.')
  }
  const session = {
    accessToken: token.access_token, identityToken: token.id_token, expiresAt: Date.now() + token.expires_in * 1000,
  }
  sessionStorage.setItem(sessionKey, JSON.stringify(session))
  return session
}

let exchange: Promise<CloudSession | null> | undefined
export function completeSignIn() {
  if (!exchange) exchange = exchangeCallback().finally(() => { exchange = undefined })
  return exchange
}

export function signOut() {
  sessionStorage.removeItem(sessionKey)
  sessionStorage.removeItem(transactionKey)
  if (loginConfigured) {
    window.location.assign(domain + '/logout?' + new URLSearchParams({ client_id: clientId, logout_uri: callback }))
  }
}

export function authHeaders(session: CloudSession, verifiedIdentity = false): Record<string, string> {
  return {
    Authorization: 'Bearer ' + session.accessToken,
    ...(verifiedIdentity ? { 'X-FogGuard-Identity': session.identityToken } : {}),
  }
}
