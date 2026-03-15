import { useState, useCallback, useEffect } from "react";
import { fetchArticles, updateArticle as apiUpdateArticle, deleteArticle as apiDeleteArticle } from "@/lib/api";
import { Article } from "../types";

export interface UseArticlesParams {
  is_read?: number;
  search?: string;
  limit?: number;
  offset?: number;
  platform?: string;
  source?: string;
  is_starred?: number;
}

export function useArticles(initialParams: UseArticlesParams = { is_read: 0, search: "" }) {
  const [articles, setArticles] = useState<Article[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fetchParams, setFetchParams] = useState<UseArticlesParams & { limit: number; offset: number }>({ 
    ...initialParams, 
    limit: 20, 
    offset: 0 
  });
  const [hasMore, setHasMore] = useState(true);
  const [allTags, setAllTags] = useState<string[]>([]);

  const loadArticles = useCallback(async (params: UseArticlesParams & { limit: number; offset: number }, append: boolean = false) => {
    if (append) setLoadingMore(true);
    else setLoading(true);
    
    setError(null);
    try {
      const data = await fetchArticles(params);
      const newArticles: Article[] = data.articles;
      
      if (append) {
        setArticles(prev => [...prev, ...newArticles]);
      } else {
        setArticles(newArticles);
      }
      
      setHasMore(newArticles.length === (params.limit || 20));
      
      // Update tags cache
      const tagsSet = new Set<string>();
      newArticles.forEach((a: Article) => {
        try {
          const parsed = JSON.parse(a.tags || "[]");
          if (Array.isArray(parsed)) parsed.forEach((t: string) => tagsSet.add(t));
        } catch (e) {}
      });
      if (tagsSet.size > 0) {
        setAllTags(prev => Array.from(new Set([...prev, ...Array.from(tagsSet)])));
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load articles";
      console.error("Failed to fetch articles:", err);
      setError(message);
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, []);

  // Only append if it's explicitly a "load more" triggered by offset change
  useEffect(() => {
    // If offset is 0, we always reset the list (initial load or filter change)
    // If offset > 0, we append
    loadArticles(fetchParams, fetchParams.offset > 0);
  }, [fetchParams, loadArticles]);

  const toggleRead = async (article: Article) => {
    const newStatus = article.is_read ? 0 : 1;
    try {
      await apiUpdateArticle(article.id, { is_read: newStatus });
      // Remove from current view if filtering by is_read:0
      if (fetchParams.is_read === 0 && newStatus === 1) {
        setArticles(prev => prev.filter(a => a.id !== article.id));
      } else {
        setArticles(prev => prev.map(a => a.id === article.id ? { ...a, is_read: newStatus } : a));
      }
    } catch (err) {
      throw new Error(err instanceof Error ? err.message : "Failed to update read status");
    }
  };

  const toggleStar = async (article: Article) => {
    const newStatus = article.is_starred ? 0 : 1;
    try {
      await apiUpdateArticle(article.id, { is_starred: newStatus });
      setArticles(prev => prev.map(a => a.id === article.id ? { ...a, is_starred: newStatus } : a));
    } catch (err) {
      throw new Error(err instanceof Error ? err.message : "Failed to update star status");
    }
  };

  const deleteArticle = async (articleId: number) => {
    try {
      await apiDeleteArticle(articleId);
      setArticles(prev => prev.filter(a => a.id !== articleId));
    } catch (err) {
      throw new Error(err instanceof Error ? err.message : "Failed to delete article");
    }
  };

  const loadMore = () => {
    if (loading || loadingMore || !hasMore) return;
    const nextOffset = (fetchParams.offset || 0) + (fetchParams.limit || 20);
    const nextParams = { ...fetchParams, offset: nextOffset };
    setFetchParams(nextParams);
    // Note: useEffect will trigger loadArticles
  };

  const refresh = (newParams?: Partial<UseArticlesParams>) => {
    setFetchParams(prev => ({
      ...prev,
      ...newParams,
      offset: 0
    }));
  };

  return {
    articles,
    loading,
    loadingMore,
    error,
    allTags,
    fetchParams,
    setFetchParams,
    hasMore,
    loadMore,
    refresh,
    toggleRead,
    toggleStar,
    deleteArticle
  };
}
