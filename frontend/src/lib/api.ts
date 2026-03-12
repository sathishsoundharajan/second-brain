
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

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

export async function fetchGraphData(params: { tag?: string; platform?: string } = {}) {
  const query = new URLSearchParams();
  if (params.tag) query.append("tag", params.tag);
  if (params.platform) query.append("platform", params.platform);

  const response = await fetch(`${API_BASE_URL}/api/graph?${query.toString()}`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Failed to fetch graph data");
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
