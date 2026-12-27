export const API_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const TOKEN_KEY = "twiggy_genie_token";
const CART_KEY = "twiggy_genie_cart_id";
const CONV_KEY = "twiggy_genie_conversation_id";

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function setStoredToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function getStoredCartId() {
  let id = localStorage.getItem(CART_KEY);
  if (!id) {
    id = `web-${crypto.randomUUID().slice(0, 12)}`;
    localStorage.setItem(CART_KEY, id);
  }
  return id;
}

export function resetStoredCartId() {
  const id = `web-${crypto.randomUUID().slice(0, 12)}`;
  localStorage.setItem(CART_KEY, id);
  return id;
}

export function getStoredConversationId() {
  return localStorage.getItem(CONV_KEY) || "";
}

export function setStoredConversationId(id) {
  if (id) localStorage.setItem(CONV_KEY, id);
  else localStorage.removeItem(CONV_KEY);
}

function buildHeaders(token, hasJson = true) {
  const headers = {};
  if (hasJson) headers["Content-Type"] = "application/json";
  if (token) headers["Authorization"] = `Bearer ${token}`;
  return headers;
}

async function parseResponse(res) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data?.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : detail?.message || `Request failed (${res.status})`;
    const err = new Error(msg);
    err.status = res.status;
    err.payload = data;
    throw err;
  }
  return data;
}

export async function apiHealth() {
  return parseResponse(await fetch(`${API_URL}/health`));
}

export async function apiStats() {
  return parseResponse(await fetch(`${API_URL}/dataset/stats`));
}

export async function apiCreateToken(profile) {
  return parseResponse(
    await fetch(`${API_URL}/api/eval/token`, {
      method: "POST",
      headers: buildHeaders("", true),
      body: JSON.stringify(profile),
    })
  );
}

export async function apiGetMe(token) {
  return parseResponse(
    await fetch(`${API_URL}/api/me`, {
      headers: buildHeaders(token, false),
    })
  );
}

export async function apiUpdateMe(token, updates) {
  return parseResponse(
    await fetch(`${API_URL}/api/me`, {
      method: "PATCH",
      headers: buildHeaders(token, true),
      body: JSON.stringify(updates),
    })
  );
}

export async function apiGetMemory(token) {
  return parseResponse(
    await fetch(`${API_URL}/agent/memory`, {
      headers: buildHeaders(token, false),
    })
  );
}

export async function apiUpdateMemory(token, updates) {
  return parseResponse(
    await fetch(`${API_URL}/agent/memory`, {
      method: "PUT",
      headers: buildHeaders(token, true),
      body: JSON.stringify(updates),
    })
  );
}

export async function apiGetRestaurants({ city, cuisine, query, min_rating, open_only = true } = {}) {
  const params = new URLSearchParams();
  if (city) params.set("city", city);
  if (cuisine) params.set("cuisine", cuisine);
  if (query) params.set("query", query);
  if (min_rating != null && min_rating !== "") params.set("min_rating", String(min_rating));
  params.set("open_only", String(open_only));
  return parseResponse(await fetch(`${API_URL}/restaurants?${params.toString()}`));
}

export async function apiGetMenu(restaurantId) {
  return parseResponse(await fetch(`${API_URL}/restaurants/${encodeURIComponent(restaurantId)}/menu`));
}

export async function apiSearchDishes({ city, query, diet, allergens, max_price, limit = 24 } = {}) {
  const params = new URLSearchParams();
  if (city) params.set("city", city);
  if (query) params.set("query", query);
  if (diet && diet !== "any") params.set("diet", diet);
  if (allergens?.length) params.set("allergens", allergens.join(","));
  if (max_price) params.set("max_price", String(max_price));
  params.set("limit", String(limit));
  return parseResponse(await fetch(`${API_URL}/dishes/search?${params.toString()}`));
}

export async function apiGetCart(token, cartId) {
  return parseResponse(
    await fetch(`${API_URL}/commerce/cart/${encodeURIComponent(cartId)}`, {
      headers: buildHeaders(token, false),
    })
  );
}

export async function apiAddToCart(token, cartId, dishId, quantity = 1) {
  return parseResponse(
    await fetch(`${API_URL}/commerce/cart/${encodeURIComponent(cartId)}/items`, {
      method: "POST",
      headers: buildHeaders(token, true),
      body: JSON.stringify({ dish_id: dishId, quantity }),
    })
  );
}

export async function apiUpdateCartItem(token, cartId, dishId, quantity) {
  return parseResponse(
    await fetch(
      `${API_URL}/commerce/cart/${encodeURIComponent(cartId)}/items/${encodeURIComponent(dishId)}`,
      {
        method: "PATCH",
        headers: buildHeaders(token, true),
        body: JSON.stringify({ quantity }),
      }
    )
  );
}

export async function apiRemoveCartItem(token, cartId, dishId) {
  return parseResponse(
    await fetch(
      `${API_URL}/commerce/cart/${encodeURIComponent(cartId)}/items/${encodeURIComponent(dishId)}`,
      {
        method: "DELETE",
        headers: buildHeaders(token, false),
      }
    )
  );
}

export async function apiPreviewOrder(token, cartId, deliveryAddress) {
  return parseResponse(
    await fetch(`${API_URL}/commerce/cart/${encodeURIComponent(cartId)}/preview`, {
      method: "POST",
      headers: buildHeaders(token, true),
      body: JSON.stringify({ delivery_address: deliveryAddress || null }),
    })
  );
}

export async function apiPlaceOrder(token, cartId, payload) {
  return parseResponse(
    await fetch(`${API_URL}/commerce/cart/${encodeURIComponent(cartId)}/place`, {
      method: "POST",
      headers: buildHeaders(token, true),
      body: JSON.stringify(payload),
    })
  );
}

export async function apiListOrders(token) {
  return parseResponse(
    await fetch(`${API_URL}/commerce/orders`, {
      headers: buildHeaders(token, false),
    })
  );
}

export async function apiTrackOrder(token, orderId) {
  return parseResponse(
    await fetch(`${API_URL}/commerce/orders/${encodeURIComponent(orderId)}/track`, {
      headers: buildHeaders(token, false),
    })
  );
}

export async function apiCancelOrder(token, orderId, reason = "Cancelled by user") {
  return parseResponse(
    await fetch(`${API_URL}/commerce/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: "POST",
      headers: buildHeaders(token, true),
      body: JSON.stringify({ reason }),
    })
  );
}

/**
 * Stream chat via SSE (POST /agent/chat/stream).
 * Invokes `onEvent(eventName, payload)` for every server event.
 */
export async function apiStreamChat(token, body, onEvent, signal) {
  const response = await fetch(`${API_URL}/agent/chat/stream`, {
    method: "POST",
    headers: buildHeaders(token, true),
    body: JSON.stringify(body),
    signal,
  });

  if (!response.ok || !response.body) {
    throw new Error(`Streaming chat failed (HTTP ${response.status})`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";

    for (const block of blocks) {
      const lines = block.split("\n");
      let eventName = "message";
      let dataStr = "";
      for (const line of lines) {
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
      }
      if (dataStr) {
        try {
          onEvent(eventName, JSON.parse(dataStr));
        } catch {
          // Skip malformed chunk
        }
      }
    }
  }
}
