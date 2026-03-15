from typing import Any

from pydantic import BaseModel


# --- Generic ---
class StatusResponse(BaseModel):
    status: str
    message: str | None = None

# --- Articles ---
class ArticleCreate(BaseModel):
    url: str
    title: str | None = None
    highlight: str | None = None
    selection: str | None = None
    source: str = "manual"
    notes: str | None = None
    tags: str | None = "[]"
    raw_html: str | None = None
    clean_text: str | None = None
    thumbnail_url: str | None = None

class ArticleUpdate(BaseModel):
    title: str | None = None
    summary: str | None = None
    is_read: int | None = None
    is_starred: int | None = None
    notes: str | None = None
    tags: str | None = None
class ArticleBulkAction(BaseModel):
    ids: list[int]
    action: str  # 'read', 'unread', 'star', 'unstar', 'archive', 'delete'
    data: dict[str, Any] | None = None

class ArticleResponse(BaseModel):
    id: int
    url: str
    title: str | None = None
    author: str | None = None
    summary: str | None = None
    platform: str | None = None
    source: str
    content_type: str | None = None
    tags: str
    is_read: int
    is_starred: int
    created_at: str
    updated_at: str
    notes: str | None = None

class ArticleListResponse(BaseModel):
    articles: list[dict[str, Any]]
    total: int | None = None

# --- Feeds ---
class FeedCreate(BaseModel):
    url: str
    name: str | None = None
    category: str = "general"

class FeedResponse(BaseModel):
    id: int
    url: str
    name: str | None = None
    category: str
    is_active: int
    last_fetched: str | None = None

class FeedListResponse(BaseModel):
    feeds: list[dict[str, Any]]

# --- Graph ---
class GraphNode(BaseModel):
    id: str
    name: str
    type: str
    count: int | None = 1
    cluster_id: int | None = None
    thematic_label: str | None = None
    group: int | None = 1

class GraphLink(BaseModel):
    source: str
    target: str
    weight: int
    value: int | None = None
    type: str | None = None

class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    links: list[GraphLink]

# --- Insights ---
class InsightsResponse(BaseModel):
    insights: dict[str, Any]

# --- Stats ---
class StatsResponse(BaseModel):
    total: int
    unread: int
    starred: int
    pending_queue: int
    by_platform: list[dict[str, Any]]
