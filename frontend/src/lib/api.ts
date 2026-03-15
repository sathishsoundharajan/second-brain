
const getApiBaseUrl = () => {
  if (typeof window !== "undefined") {
    // If we're on a mobile device or remote laptop on the same wifi,
    // the hostname will be something like 192.168.1.5 instead of localhost.
    const hostname = window.location.hostname;
    // We assume the backend is on the same host but port 8000
    return `${window.location.protocol}//${hostname}:8000`;
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
};

const API_BASE_URL = getApiBaseUrl();

export async function fetchArticles(params: { 
  search?: string; 
  limit?: number; 
  offset?: number;
  platform?: string;
  source?: string;
  is_read?: number;
  is_starred?: number;
} = {}) {
  const query = new URLSearchParams();
  if (params.search) query.append("search", params.search);
  if (params.limit) query.append("limit", params.limit.toString());
  if (params.offset) query.append("offset", params.offset.toString());
  if (params.platform) query.append("platform", params.platform);
  if (params.source) query.append("source", params.source);
  if (params.is_read !== undefined) query.append("is_read", params.is_read.toString());
  if (params.is_starred !== undefined) query.append("is_starred", params.is_starred.toString());

  const response = await fetch(`${API_BASE_URL}/api/articles?${query.toString()}`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Failed to fetch articles");
  return response.json();
}

export async function createArticle(data: {
  url: string,
  source?: string,
  notes?: string,
  tags?: string
}) {
  const response = await fetch(`${API_BASE_URL}/api/articles`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) throw new Error("Failed to create article");
  return response.json();
}

export async function updateArticle(articleId: number, data: {
  is_read?: number,
  is_starred?: number,
  notes?: string,
  tags?: string
}) {
  const response = await fetch(`${API_BASE_URL}/api/articles/${articleId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) throw new Error("Failed to update article");
  return response.json();
}

export async function deleteArticle(articleId: number) {
  const response = await fetch(`${API_BASE_URL}/api/articles/${articleId}`, {
    method: "DELETE",
  });
  if (!response.ok) throw new Error("Failed to delete article");
  return response.json();
}

export async function fetchFeeds() {
  const response = await fetch(`${API_BASE_URL}/api/feeds`);
  if (!response.ok) throw new Error("Failed to fetch feeds");
  return response.json();
}

export async function deleteFeed(feedId: number) {
  const response = await fetch(`${API_BASE_URL}/api/feeds/${feedId}`, {
    method: "DELETE",
  });
  if (!response.ok) throw new Error("Failed to delete feed");
  return response.json();
}

interface GraphParams {
  tag?: string;
  platform?: string;
  minWeight?: number;
  includeArticles?: boolean;
}

export async function fetchGraphData(params: GraphParams = {}): Promise<{ nodes: any[], links: any[] }> {
  const searchParams = new URLSearchParams();
  if (params.tag) searchParams.append("tag", params.tag);
  if (params.platform) searchParams.append("platform", params.platform);
  if (params.minWeight) searchParams.append("min_weight", params.minWeight.toString());
  if (params.includeArticles) searchParams.append("include_articles", "true");

  const response = await fetch(`${API_BASE_URL}/api/graph?${searchParams.toString()}`);
  if (!response.ok) throw new Error("Graph fetch failed");
  return response.json();
}

export async function fetchInsights() {
  const response = await fetch(`${API_BASE_URL}/api/insights`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Failed to fetch insights");
  return response.json();
}

export async function exportArticle(articleId: number) {
  const response = await fetch(`${API_BASE_URL}/api/articles/${articleId}/export`);
  if (!response.ok) throw new Error("Failed to export article");
  return response.json();
}

export async function fetchStats() {
  const response = await fetch(`${API_BASE_URL}/api/stats`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Failed to fetch stats");
  return response.json();
}

export async function sendChatMessage(message: string) {
  const response = await fetch(`${API_BASE_URL}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!response.ok) throw new Error("Failed to get response from Brain");
  return response.json();
}

export async function fetchSemanticSearch(q: string, limit: number = 5) {
  const response = await fetch(`${API_BASE_URL}/api/chat/semantic-search?q=${encodeURIComponent(q)}&limit=${limit}`);
  if (!response.ok) throw new Error("Semantic search failed");
  return response.json();
}

export async function shareArticle(id: number, expiryDays: number = 7) {
  const resp = await fetch(`${API_BASE_URL}/api/share`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ article_id: id, expiry_days: expiryDays }),
  });
  if (!resp.ok) throw new Error("Failed to share article");
  return resp.json();
}

export async function shareCluster(id: number, expiryDays: number = 7) {
  const resp = await fetch(`${API_BASE_URL}/api/share`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cluster_id: id, expiry_days: expiryDays }),
  });
  if (!resp.ok) throw new Error("Failed to share cluster");
  return resp.json();
}

export async function fetchSharedContent(token: string) {
  const resp = await fetch(`${API_BASE_URL}/api/share/view/${token}`);
  if (!resp.ok) {
    if (resp.status === 410) throw new Error("Link expired");
    throw new Error("Shared content not found");
  }
  return resp.json();
}

export async function fetchConfig() {
  const resp = await fetch(`${API_BASE_URL}/api/system/config`);
  if (!resp.ok) throw new Error("Failed to fetch system config");
  return resp.json();
}

export async function fetchNetworkInfo() {
  const resp = await fetch(`${API_BASE_URL}/api/system/network`);
  if (!resp.ok) throw new Error("Failed to fetch network info");
  return resp.json();
}

export async function updateConfig(data: Record<string, any>) {
  const resp = await fetch(`${API_BASE_URL}/api/system/config`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!resp.ok) throw new Error("Failed to update system config");
  return resp.json();
}
