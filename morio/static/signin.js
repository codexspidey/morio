// A redirect needs temporary PKCE state. Access tokens stay in memory.
const redirect = location.origin + "/"
const stateKey = "morio.pkce"
const params = new URLSearchParams(location.search)
if (location.search || location.hash) history.replaceState(null, "", "/")

export class RequestError extends Error {
  constructor(status) {
    super("Request failed")
    this.status = status
  }
}

export async function request(path, options = {}) {
  const result = await fetch(path, {
    signal: AbortSignal.timeout(20000),
    redirect: "error",
    ...options,
  })
  if (!result.ok) throw new RequestError(result.status)
  return result
}

export async function configuration() {
  const config = await (await request("/login-config")).json()
  if (!Object.keys(config).length) return null
  if (!config.client_id || ![config.authorize_url, config.token_url].every(endpoint => {
    const url = new URL(endpoint)
    return url.protocol === "https:" || (redirect === "http://localhost:8000/" &&
      url.origin === "http://localhost:18090" && url.pathname.startsWith("/realms/morio/"))
  })) throw new Error("Invalid identity provider")
  return config
}

function encode(bytes) {
  return btoa(String.fromCharCode(...new Uint8Array(bytes)))
    .replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "")
}

export async function redirectToLogin(config, draft) {
  const state = crypto.randomUUID()
  const verifier = encode(crypto.getRandomValues(new Uint8Array(32)))
  const challenge = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))
  const url = new URL(config.authorize_url)
  const fields = {
    client_id: config.client_id, redirect_uri: redirect, response_type: "code",
    scope: config.scope || "openid", audience: config.audience, state,
    code_challenge: encode(challenge), code_challenge_method: "S256",
  }
  for (const [key, value] of Object.entries(fields)) url.searchParams.set(key, value)
  sessionStorage.setItem(stateKey, JSON.stringify({ state, verifier, draft }))
  location.assign(url)
}

export async function finishLogin(config, restoreDraft) {
  const saved = sessionStorage.getItem(stateKey)
  sessionStorage.removeItem(stateKey)
  if (!params.has("code") && !params.has("error")) return null
  const pending = JSON.parse(saved)
  if (!pending?.state || pending.state !== params.get("state")) throw new Error("Invalid state")
  restoreDraft(pending.draft)
  if (params.has("error")) throw new Error("Login cancelled")
  const response = await request(config.token_url, {
    method: "POST",
    body: new URLSearchParams({
      grant_type: "authorization_code", client_id: config.client_id, redirect_uri: redirect,
      code_verifier: pending.verifier, code: params.get("code"),
    }),
  })
  const { access_token } = await response.json()
  if (!access_token) throw new Error("No access token")
  return access_token
}
