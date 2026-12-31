export const token = {
  get: () => sessionStorage.getItem("token"),
  set: (value: string) => sessionStorage.setItem("token", value),
  clear: () => sessionStorage.removeItem("token"),
};

export async function api<T = any>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: {
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      ...(token.get() ? { Authorization: `Bearer ${token.get()}` } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 401 && path !== "/auth/login") {
    token.clear();
    location.assign("/login");
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail.map((d) => `${d.loc?.slice(1).join(".")}: ${d.msg}`).join("; ")
        : detail || `Request failed (${response.status})`,
    );
  }
  return data as T;
}
