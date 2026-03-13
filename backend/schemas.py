from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

# --- Generic ---
class StatusResponse(BaseModel):
    status: str
    message: Optional[str] = None

# --- Articles ---
class ArticleCreate(BaseModel):
    url: str
    title: Optional[str] = None
    highlight: Optional[str] = None
    selection: Optional[str] = None
    source: str = "manual"
    notes: Optional[str] = None
    tags: Optional[str] = "[]"
    raw_html: Optional[str] = None
    clean_text: Optional[str] = None
    thumbnail_url: Optional[str] = None

class ArticleUpdate(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    is_read: Optional[int] = None
    is_starred: Optional[int] = None
    notes: Optional[str] = None
    tags: Optional[str] = None
class ArticleBulkAction(BaseModel):
    ids: List[int]
    action: str  # 'read', 'unread', 'star', 'unstar', 'archive', 'delete'
    data: Optional[Dict[str, Any]] = None

class ArticleResponse(BaseModel):
    id: int
    url: str
    title: Optional[str] = None
    author: Optional[str] = None
    summary: Optional[str] = None
    platform: Optional[str] = None
    source: str
    content_type: Optional[str] = None
    tags: str
    is_read: int
    is_starred: int
    created_at: str
    updated_at: str
    notes: Optional[str] = None

class ArticleListResponse(BaseModel):
    articles: List[Dict[str, Any]]
    total: Optional[int] = None

# --- Feeds ---
class FeedCreate(BaseModel):
    url: str
    name: Optional[str] = None
    category: str = "general"

class FeedResponse(BaseModel):
    id: int
    url: str
    name: Optional[str] = None
    category: str
    is_active: int
    last_fetched: Optional[str] = None

class FeedListResponse(BaseModel):
    feeds: List[Dict[str, Any]]

# --- Graph ---
class GraphNode(BaseModel):
    id: str
    name: str
    type: str
    count: Optional[int] = 1
    cluster_id: Optional[int] = None
    thematic_label: Optional[str] = None
    group: Optional[int] = 1

class GraphLink(BaseModel):
    source: str
    target: str
    weight: int
    value: Optional[int] = None
    type: Optional[str] = None

class GraphResponse(BaseModel):
    nodes: List[GraphNode]
    links: List[GraphLink]

# --- Insights ---
class InsightsResponse(BaseModel):
    trending_topics: List[Dict[str, Any]]
    central_concepts: List[str]
    suggested_connections: List[Dict[str, Any]]
    generated_at: str

# --- Stats ---
class StatsResponse(BaseModel):
    total: int
    unread: int
    starred: int
    pending_queue: int
    by_platform: List[Dict[str, Any]]
