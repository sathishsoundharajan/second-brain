import { useState, useCallback, useEffect } from "react";
import { fetchFeeds, deleteFeed as apiDeleteFeed } from "@/lib/api";

export interface Feed {
  id: number;
  url: string;
  name?: string;
  category: string;
  is_active: number;
  last_fetched?: string;
}

export function useFeeds() {
  const [feeds, setFeeds] = useState<Feed[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadFeeds = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchFeeds();
      setFeeds(data.feeds.filter((f: Feed) => f.is_active));
    } catch (err) {
      console.error("Failed to fetch feeds:", err);
      setError(err instanceof Error ? err.message : "Failed to load feeds");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadFeeds();
  }, [loadFeeds]);

  const deleteFeed = async (feedId: number) => {
    try {
      await apiDeleteFeed(feedId);
      setFeeds(prev => prev.filter(f => f.id !== feedId));
    } catch (err) {
      throw new Error(err instanceof Error ? err.message : "Failed to delete feed");
    }
  };

  return {
    feeds,
    loading,
    error,
    refresh: loadFeeds,
    deleteFeed
  };
}
