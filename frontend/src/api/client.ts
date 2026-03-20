const API_URL = import.meta.env.VITE_API_URL || "";

let getTokenFn: (() => Promise<string>) | null = null;

export function setTokenProvider(fn: () => Promise<string>) {
  getTokenFn = fn;
}

async function request(path: string, options: RequestInit = {}) {
  const token = getTokenFn ? await getTokenFn() : "";
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      Authorization: token,
      ...options.headers,
    },
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: "Request failed" }));
    throw new Error(error.error || `HTTP ${response.status}`);
  }

  return response.json();
}

export const api = {
  capture: (text: string) =>
    request("/capture", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  getDashboard: () => request("/dashboard"),

  getItemsByType: (type: string, status?: string) => {
    const params = status ? `?status=${status}` : "";
    return request(`/items/${type}${params}`);
  },

  updateItem: (itemId: string, updates: { status: string }) =>
    request(`/items/${itemId}`, {
      method: "PUT",
      body: JSON.stringify(updates),
    }),
};
