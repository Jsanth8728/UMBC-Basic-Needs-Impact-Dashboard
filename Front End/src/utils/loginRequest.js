export async function loginRequest(userId, password, request = fetch) {
  let response;
  try {
    response = await request("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId, password }),
    });
  } catch {
    throw new Error("Unable to connect to the server. Check your connection and try again.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail :
      response.status >= 500 ? "The login service encountered a server error. Please try again." : "Login failed. Please try again.");
  }
  if (!data?.access_token || !data?.user_id || !data?.role) {
    throw new Error("The login service returned an unexpected response. Please try again.");
  }
  return data;
}
