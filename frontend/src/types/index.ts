export interface Article {
  id: number;
  url: string;
  title: string;
  author?: string;
  summary?: string;
  platform?: string;
  source: string;
  content_type?: string;
  tags: string; // JSON string from DB
  is_read: number;
  is_starred: number;
  created_at: string;
  updated_at: string;
  notes?: string;
  thumbnail_url?: string;
  thematic_label?: string;
  clean_text?: string;
}

export interface Feed {
  id: number;
  url: string;
  name?: string;
  category: string;
  is_active: number;
  last_fetched?: string;
}

export interface GraphNode {
  id: string;
  name: string;
  type: string;
  val: number;
  cluster_id?: string;
  x?: number;
  y?: number;
  fx?: number | null;
  fy?: number | null;
}

export interface GraphLink {
  source: string;
  target: string;
  weight: number;
}

export interface Stats {
  total: number;
  unread: number;
  starred: number;
  pending_queue: number;
  by_platform: { platform: string; count: number }[];
}

export interface QueueMetric {
  stage: string;
  status: string;
  count: number;
}
