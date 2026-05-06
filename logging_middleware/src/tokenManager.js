// ─── Token Manager ─────────────────────────────────────────────────────────
// Fetches and caches the auth token. Auto-refreshes when expired.

const axios = require("axios");
const CONFIG = require("./config");

let cachedToken = null;
let tokenFetchedAt = null;
const TOKEN_TTL_MS = 55 * 60 * 1000; // refresh every 55 minutes (safe margin)

async function getAuthToken() {
  const now = Date.now();

  // Return cached token if still valid
  if (cachedToken && tokenFetchedAt && now - tokenFetchedAt < TOKEN_TTL_MS) {
    return cachedToken;
  }

  try {
    const response = await axios.post(`${CONFIG.BASE_URL}/auth`, {
      email: CONFIG.email,
      name: CONFIG.name,
      rollNo: CONFIG.rollNo,
      accessCode: CONFIG.accessCode,
      clientID: CONFIG.clientID,
      clientSecret: CONFIG.clientSecret,
    });

    // The token field — adjust key if the actual response uses a different name
    const token =
      response.data.token ||
      response.data.accessToken ||
      response.data.authToken ||
      response.data.access_token;

    if (!token) {
      console.error("[Logger] Auth response received but no token found. Full response:", response.data);
      throw new Error("Token not found in auth response");
    }

    cachedToken = token;
    tokenFetchedAt = now;
    console.log("[Logger] Auth token obtained successfully.");
    return cachedToken;
  } catch (err) {
    const detail = err.response
      ? `Status ${err.response.status}: ${JSON.stringify(err.response.data)}`
      : err.message;
    console.error(`[Logger] Failed to obtain auth token — ${detail}`);
    throw err;
  }
}

// Call this if you ever want to force a token refresh
function clearTokenCache() {
  cachedToken = null;
  tokenFetchedAt = null;
}

module.exports = { getAuthToken, clearTokenCache };