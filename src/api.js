const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new ApiError("Backend is unreachable. Check that the API is running.");
  }

  let payload = {};
  try {
    payload = await response.json();
  } catch {
    if (response.ok) return null;
  }

  if (!response.ok) {
    throw new ApiError(
      payload.detail || payload.error || `Request failed (${response.status})`,
      response.status,
    );
  }
  return payload;
}

export function getHealth() {
  return request("/health");
}

export function getPipelineStatus() {
  return request("/pipeline/status");
}

export function startPipeline(userId) {
  return request("/pipeline/start", {
    method: "POST",
    body: JSON.stringify({ user_id: userId }),
  });
}

export function stopPipeline() {
  return request("/pipeline/stop", { method: "POST" });
}

export function getUsers() {
  return request("/users");
}

export function getUserSessions(userId) {
  return request(`/users/${encodeURIComponent(userId)}/sessions`);
}

export function getSessionSummary(userId, sessionId) {
  return request(
    `/users/${encodeURIComponent(userId)}/session/${encodeURIComponent(sessionId)}/summary`,
  );
}

export function getEpisodeExtractedText(userId, sessionId, episodeId) {
  return request(
    `/users/${encodeURIComponent(userId)}/session/${encodeURIComponent(sessionId)}/episode/${encodeURIComponent(episodeId)}/text`,
  );
}

export function getAdminStats() {
  return request("/admin/stats");
}
