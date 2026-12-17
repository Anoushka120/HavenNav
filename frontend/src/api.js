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
    if (
      response.status === 401 &&
      path != "/auth/login" &&
      token &&
      sessionStorage.getItem(role) === token
    ) {
      sessionStorage.removeItem(role);
      location.replace(role === "organizer" ? "/organizer" : "/");
    }
    throw new Error(
      (await response.json().catch(() => ({}))).detail ||
        "Service unavailable. Please try again.",
    );
  }
  const data = await response.json();
  if (Array.isArray(data))
    data.nextCursor = response.headers.get("X-Next-Cursor");
  return data;
}
