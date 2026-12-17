export async function api(
  path,
  body,
  method = body ? "POST" : "GET",
  role = "attendee",
) {
  const token = sessionStorage.getItem(role);
  const response = await fetch(
    (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000") + path,
    {
      method,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(10000),
    },
  );
  if (!response.ok) {
    if (response.status === 401 && path != "/auth/login") {
      sessionStorage.removeItem(role);
      location.assign("/");
    }
    throw new Error(
      (await response.json().catch(() => ({}))).detail ||
        "Service unavailable. Please try again.",
    );
  }
  return response.json();
}
