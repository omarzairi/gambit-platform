// HTTP client for the Agent Core.

async function post(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${response.status}`);
  }
  return data;
}

export const sendMessage = (threadId, message) => post("/chat", { thread_id: threadId, message });
export const sendDecision = (threadId, decision) => post("/confirm", { thread_id: threadId, decision });

export async function serverStatus() {
  const response = await fetch("/servers");
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
