
"use client";

import { useEffect, useState, useCallback, useMemo } from "react";
import { Sidebar } from "@/components/Sidebar";
import { TopBar } from "@/components/TopBar";
import { ArticleCard } from "@/components/ArticleCard";
import { KnowledgeGraph } from "@/components/KnowledgeGraph";
import { InsightsDashboard } from "@/components/InsightsDashboard";
import { AddThoughtModal } from "@/components/AddThoughtModal";
import { ArticleNoteModal } from "@/components/ArticleNoteModal";
import { SettingsView } from "@/components/SettingsView";
import { ChatInterface } from "@/components/ChatInterface";
import { fetchArticles, updateArticle, deleteArticle, fetchFeeds, deleteFeed, fetchSemanticSearch } from "@/lib/api";
import { useArticles } from "@/hooks/useArticles";
import { useFeeds } from "@/hooks/useFeeds";
import { useKeyboardShortcuts } from "@/hooks/useKeyboardShortcuts";
import { Article, Feed } from "@/types";
import { Loader2, Search as SearchIcon, Filter, Layers, Inbox, Tags as TagsIcon, Network, ChevronDown, ChevronUp, Zap, Globe, Github, Youtube, BookOpen, Twitter, MessageSquare, X, LayoutGrid, FileText } from "lucide-react";
import ReactMarkdown from "react-markdown";

const COLLECTS = [
  { id: "blog", label: "Readings & Blogs", icon: BookOpen, color: "text-blue-600", bg: "bg-blue-50" },
  { id: "twitter", label: "X / Twitter Intel", icon: Twitter, color: "text-sky-500", bg: "bg-sky-50" },
  { id: "youtube", label: "Video Intelligence", icon: Youtube, color: "text-red-500", bg: "bg-red-50" },
  { id: "github", label: "Dev Repositories", icon: Github, color: "text-gray-800", bg: "bg-gray-100" },
  { id: "rss", label: "RSS Feed Stream", icon: Globe, color: "text-emerald-500", bg: "bg-emerald-50" },
];

export default function Home() {
  const [selectedSynthesis, setSelectedSynthesis] = useState<Article | null>(null);

  const {
    articles, loading, loadingMore, allTags, fetchParams, setFetchParams, hasMore, loadMore,
    toggleRead, toggleStar, deleteArticle, refresh
  } = useArticles({ is_read: 0, search: "" });

  const [searchType, setSearchType] = useState<'keyword' | 'semantic'>('keyword');
  const [semanticResults, setSemanticResults] = useState<Article[] | null>(null);
  const [searchLoading, setSearchLoading] = useState(false);

  const [searchQuery, setSearchQuery] = useState("");
  const [activeView, setActiveView] = useState("inbox");
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [activeCollect, setActiveCollect] = useState<string | null>(null);
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [selectedArticleForNote, setSelectedArticleForNote] = useState<Article | null>(null);
  const [showGraph, setShowGraph] = useState(false);
  const [errorToast, setErrorToast] = useState<string | null>(null);
  const [isOnline, setIsOnline] = useState(true);
  const [selectedIndex, setSelectedIndex] = useState(-1);

  useKeyboardShortcuts({
    onSearchFocus: () => {
      document.getElementById("search-input")?.focus();
    },
    onNextItem: () => {
      setSelectedIndex(prev => Math.min(prev + 1, articles.length - 1));
    },
    onPrevItem: () => {
      setSelectedIndex(prev => Math.max(prev - 1, 0));
    },
    onAction: () => {
      if (selectedIndex >= 0 && articles[selectedIndex]) {
        window.open(articles[selectedIndex].url, "_blank");
      }
    }
  });

  const showToast = (msg: string) => {
    setErrorToast(msg);
    setTimeout(() => setErrorToast(null), 5000);
  };

  const handleToggleRead = async (article: Article) => {
    try {
      await toggleRead(article);
    } catch (e: any) {
      showToast(e.message);
    }
  };

  const handleToggleStar = async (article: Article) => {
    try {
      await toggleStar(article);
    } catch (e: any) {
      showToast(e.message);
    }
  };

  const handleDelete = async (articleId: number) => {
    try {
      await deleteArticle(articleId);
    } catch (e: any) {
      showToast(e.message);
    }
  };

  const handleSearch = (query: string) => {
    setSearchQuery(query);
    if (searchType === 'keyword') {
      refresh({ search: query });
      setSemanticResults(null);
    } else if (query.trim()) {
      performSemanticSearch(query);
    } else {
      setSemanticResults(null);
      refresh({ search: "" });
    }
  };

  const performSemanticSearch = async (query: string) => {
    try {
      setSearchLoading(true);
      const results = await fetchSemanticSearch(query);
      setSemanticResults(results);
    } catch (e: any) {
      showToast(e.message);
    } finally {
      setSearchLoading(false);
    }
  };

  useEffect(() => {
    if (searchType === 'semantic' && searchQuery.trim()) {
      performSemanticSearch(searchQuery);
    } else if (searchType === 'keyword') {
      setSemanticResults(null);
      refresh({ search: searchQuery });
    }
  }, [searchType]);

  useEffect(() => {
    const checkHealth = async () => {
      try {
        const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/health`);
        setIsOnline(res.ok);
      } catch (e) {
        setIsOnline(false);
      }
    };
    const healthInterval = setInterval(checkHealth, 30000);
    checkHealth();
    return () => clearInterval(healthInterval);
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      if (searchType === 'keyword') {
        setFetchParams((prev) => ({ ...prev, search: searchQuery }));
      }
    }, 400);
    return () => clearTimeout(timer);
  }, [searchQuery, searchType]);

  const handleSidebarNavigate = (id: string) => {
    setActiveView(id);
    setSearchQuery("");
    setIsSidebarOpen(false); // Close mobile sidebar on navigate

    if (id === "settings") return;

    if (id === "inbox") {
      setActiveCollect(null);
      refresh({ is_read: 0, search: "" });
    } else if (id === "collects") {
      setActiveCollect(null);
      refresh({ is_read: undefined, search: "" });
    } else if (id === "tags") {
      setActiveCollect(null);
      refresh({ is_read: undefined, search: "" });
    } else if (id === "insights") {
      setActiveCollect(null);
      refresh({ is_read: undefined, search: "" });
    } else if (id === "graph") {
      setActiveCollect(null);
      refresh({ is_read: undefined, search: "" });
    }
  };

  const handleCollectSelect = (id: string) => {
    if (activeCollect === id) {
      setActiveCollect(null);
      refresh({ search: searchQuery });
    } else {
      setActiveCollect(id);
      if (id === "rss") {
        refresh({ source: "rss", search: searchQuery });
      } else {
        refresh({ platform: id, search: searchQuery });
      }
    }
  };

  const graphParams = useMemo(() => {
    const params: { tag?: string; platform?: string } = {};
    if (searchQuery) params.tag = searchQuery;
    if (activeCollect) params.platform = activeCollect;
    return params;
  }, [searchQuery, activeCollect]);

  return (
    <div className="flex min-h-screen bg-background text-foreground font-mono transition-all duration-700 overflow-hidden">
      <div className={`fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-[60] transition-opacity md:hidden ${isSidebarOpen ? 'opacity-100' : 'opacity-0 pointer-events-none'}`} onClick={() => setIsSidebarOpen(false)} />
      
      <div className={`fixed inset-y-0 left-0 z-[70] transition-transform duration-300 md:relative md:translate-x-0 ${isSidebarOpen ? 'translate-x-0' : '-translate-x-full'}`}>
        <Sidebar activeId={activeView} onNavigate={handleSidebarNavigate} onClose={() => setIsSidebarOpen(false)} />
      </div>

      <div className="flex-1 flex flex-col min-w-0 h-screen overflow-hidden">
        <TopBar
          searchQuery={searchQuery}
          onSearch={handleSearch}
          onAddClick={() => setIsAddModalOpen(true)}
          searchType={searchType}
          onSearchTypeChange={setSearchType}
          onMenuClick={() => setIsSidebarOpen(true)}
        />

        <main className="flex-1 overflow-y-auto h-[calc(100vh-64px)] md:h-[calc(100vh-80px)] scrollbar-hide">
          {activeView === "settings" ? (
            <SettingsView />
          ) : (
            <div className="p-4 md:p-12 pb-32">
              {/* Enhanced Header Section */}
              <div className="mb-12 border-b border-muted/30 pb-12">
                <div className="flex flex-col md:flex-row md:items-end justify-between gap-8 mb-10">
                  <div className="animate-in slide-in-from-left duration-1000">
                    <div className="flex items-center gap-3 mb-4">
                      <div className={`w-3 h-3 rounded-full bg-accent shadow-[0_0_15px_rgba(255,100,60,0.5)] ${loading ? 'animate-ping' : ''}`} />
                      <span className="text-[11px] font-black uppercase tracking-[0.4em] text-accent">
                        Cortex Link: {activeView.toUpperCase()}
                      </span>
                      <div className="ml-4 flex items-center gap-2">
                        <div className={`w-2 h-2 rounded-full ${isOnline ? 'bg-green-500 animate-pulse shadow-[0_0_8px_rgba(34,197,94,0.4)]' : 'bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.4)]'}`} />
                        <span className="text-[9px] font-black uppercase tracking-[0.2em] text-gray-400">
                          {isOnline ? "Online" : "Offline"}
                        </span>
                      </div>
                    </div>
                    <h2 className="text-3xl md:text-6xl font-black tracking-tighter mb-4 flex items-center gap-5 text-gray-900">
                      {activeView === "inbox" && <Inbox className="text-accent" size={48} strokeWidth={2.5} />}
                      {activeView === "collects" && <Layers className="text-accent" size={48} strokeWidth={2.5} />}
                      {activeView === "tags" && <TagsIcon className="text-accent" size={48} strokeWidth={2.5} />}
                      {activeView === "insights" && <Zap className="text-accent" size={48} strokeWidth={2.5} />}
                      {activeView === "graph" && <Network className="text-accent" size={48} strokeWidth={2.5} />}
                      {activeView === "inbox" ? "Inbox" : activeView === "collects" ? "Collects" : activeView === "tags" ? "Tags" : activeView === "graph" ? "Knowledge Map" : "Insights"}
                    </h2>
                    <p className="text-base text-muted-foreground font-medium max-w-xl leading-relaxed opacity-80">
                      {activeView === "inbox"
                        ? "Unread thought streams waiting for neural integration."
                        : activeView === "collects"
                        ? "Specialized knowledge repositories curated by platform."
                        : activeView === "graph"
                        ? "Birds-eye visualization of semantic connections across your brain."
                        : "Thematic clusters mapping your collective consciousness."}
                    </p>
                  </div>

                  <div className="flex items-center gap-4 animate-in fade-in slide-in-from-right duration-1000">
                    {activeView !== "insights" && activeView !== "graph" && (
                     <button
                      onClick={() => setShowGraph(!showGraph)}
                      className={`flex items-center gap-4 px-8 py-4 rounded-[2rem] text-[11px] font-black uppercase tracking-[0.2em] border shadow-sm transition-all active:scale-95 ${
                        showGraph
                          ? "bg-gray-900 text-white border-gray-900 shadow-xl"
                          : "bg-white text-gray-500 border-gray-200 hover:border-accent hover:text-accent hover:shadow-md"
                      }`}
                    >
                      <Network size={18} strokeWidth={2.5} />
                      {showGraph ? "Hide Preview" : "Graph Preview"}
                    </button>
                    )}
                  </div>
                </div>

                {/* View Specific Sub-Navigation */}
                {activeView === "collects" && (
                  <div className="flex flex-wrap gap-4 animate-in slide-in-from-bottom duration-700">
                    {COLLECTS.map(item => (
                      <button
                        key={item.id}
                        onClick={() => handleCollectSelect(item.id)}
                        className={`flex items-center gap-3 px-6 py-4 rounded-2xl border transition-all active:scale-95 ${
                          activeCollect === item.id
                            ? `${item.bg} ${item.color} border-current shadow-lg`
                            : "bg-white border-gray-100 text-gray-400 hover:border-accent hover:text-accent"
                        }`}
                      >
                        <item.icon size={20} />
                        <span className="text-xs font-black uppercase tracking-widest">{item.label}</span>
                      </button>
                    ))}
                  </div>
                )}

                {activeView === "tags" && allTags.length > 0 && (
                  <div className="flex flex-wrap gap-3 animate-in slide-in-from-bottom duration-700">
                    {allTags.map(tag => (
                      <button
                        key={tag}
                        onClick={() => setSearchQuery(tag)}
                        className={`text-[10px] font-black border px-5 py-2.5 rounded-full transition-all uppercase tracking-[0.15em] active:scale-90 ${
                          searchQuery === tag ? "bg-accent border-accent text-white shadow-xl shadow-accent/30" : "bg-white border-gray-200 text-gray-400 hover:border-accent hover:text-accent"
                        }`}
                      >
                        #{tag}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {activeView === "insights" ? (
                <div className="animate-in fade-in zoom-in-95 duration-700">
                  <InsightsDashboard />
                </div>
              ) : activeView === "graph" ? (
                <div className="animate-in fade-in zoom-in-95 duration-1000">
                   <div className="bg-white rounded-[4rem] border border-gray-100 p-8 shadow-[0_20px_50px_rgba(0,0,0,0.05)] h-[calc(100vh-350px)] min-h-[700px]">
                      <KnowledgeGraph
                        tag={searchQuery}
                        platform={activeCollect || undefined}
                        onNodeClick={(name) => setSearchQuery(name)}
                      />
                   </div>
                </div>
              ) : (
                <>
                  {/* Independent Graph Section */}
                  {showGraph && (
                    <div className="mb-20 animate-in zoom-in-95 fade-in duration-700">
                      <div className="bg-white rounded-[4rem] border border-gray-100 p-8 shadow-[0_20px_50px_rgba(0,0,0,0.05)] relative">
                        <div className="absolute top-12 left-12 z-10 flex items-center gap-4">
                           <div className="p-3 bg-accent/10 rounded-2xl text-accent">
                            <Zap size={20} fill="currentColor" />
                           </div>
                           <div>
                            <h3 className="text-[11px] font-black text-gray-900 uppercase tracking-[0.4em]">Neural Topology</h3>
                            <p className="text-[10px] text-gray-400 font-bold uppercase tracking-widest">Active Focus: {searchQuery || activeCollect || "Global"}</p>
                           </div>
                        </div>
                        <KnowledgeGraph
                          tag={searchQuery}
                          platform={activeCollect || undefined}
                          onNodeClick={(name) => setSearchQuery(name)}
                        />
                      </div>
                    </div>
                  )}

                  {/* Article Results Area */}
                  <div className="space-y-12">
                    <div className="flex items-center gap-6">
                      <h3 className="text-[11px] font-black text-gray-400 uppercase tracking-[0.5em] whitespace-nowrap">
                        {loading ? "Decrypting Signals..." : "Signal Feed"}
                      </h3>
                      <div className="flex-1 h-[1px] bg-gray-200/50" />
                      {(semanticResults || articles).length > 0 && (
                        <span className="text-[10px] font-black text-accent bg-accent/5 px-3 py-1 rounded-lg">
                          {(semanticResults || articles).length} OBJECTS FOUND
                        </span>
                      )}
                    </div>

                    {loading ? (
                      <div className="py-44 flex flex-col items-center justify-center gap-10">
                        <div className="relative">
                          <div className="absolute inset-0 animate-ping bg-accent/10 rounded-full scale-150" />
                           <div className="absolute inset-0 animate-pulse bg-accent/5 rounded-full scale-125" />
                          <Loader2 className="animate-spin text-accent relative" size={72} strokeWidth={2.5} />
                        </div>
                        <p className="text-[13px] font-black uppercase tracking-[0.6em] animate-pulse text-gray-400">Syncing Knowledge Base...</p>
                      </div>
                    ) : (
                      <div className="relative">
                        {/* RSS Feed Management Section */}
                        {activeView === "collects" && activeCollect === "rss" && (
                          <div className="mb-20 animate-in fade-in slide-in-from-top duration-700">
                            <div className="flex items-center justify-between mb-8 px-1">
                              <div>
                                <h3 className="text-sm font-black uppercase tracking-[0.4em] text-emerald-600 mb-2">Automated Streams</h3>
                                <p className="text-[11px] text-muted-foreground font-bold uppercase tracking-widest">Active Neural Subscriptions ({COLLECTS.find(c => c.id === "rss")?.label})</p>
                              </div>
                              <div className="flex items-center gap-3">
                                <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse shadow-[0_0_10px_rgba(16,185,129,0.5)]" />
                                <span className="text-[10px] font-black text-emerald-500 uppercase tracking-[0.2em]">Real-time Polling Active</span>
                              </div>
                            </div>
                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                              <FeedsList />
                            </div>
                            <div className="mt-12 h-[1px] bg-gradient-to-r from-emerald-100/50 via-gray-100 to-transparent" />
                          </div>
                        )}

                        {(semanticResults || articles).length > 0 ? (
                          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 md:gap-6">
                            {(semanticResults || articles).map((article, index) => (
                              <ArticleCard
                                key={article.id}
                                title={article.title || "Untitled Insight"}
                                summary={article.summary || "No summary available."}
                                url={article.url}
                                tags={Array.isArray(article.tags) ? article.tags : JSON.parse(article.tags || "[]")}
                                date={new Date(article.created_at).toLocaleDateString()}
                                thumbnail={article.thumbnail_url}
                                source={article.source}
                                platform={article.platform}
                                notes={article.notes}
                                isRead={article.is_read === 1}
                                isStarred={article.is_starred === 1}
                                thematicLabel={article.thematic_label}
                                onAddNote={() => setSelectedArticleForNote(article)}
                                onToggleRead={() => handleToggleRead(article)}
                                onToggleStar={() => handleToggleStar(article)}
                                onDelete={() => handleDelete(article.id)}
                                onViewSynthesis={() => setSelectedSynthesis(article)}
                              />
                            ))}
                          </div>
                        ) : (
                          <div className="w-full flex justify-center py-20 animate-in zoom-in-95 duration-700">
                            <div className="text-center border-2 border-dashed border-gray-100 rounded-[5rem] bg-white/50 backdrop-blur-md max-w-2xl w-full flex flex-col items-center gap-12 p-24 shadow-2xl shadow-gray-200/50">
                              <div className="w-36 h-36 bg-gray-50 rounded-[3rem] flex items-center justify-center text-gray-200 rotate-12 hover:rotate-0 transition-transform duration-1000 shadow-inner">
                                <SearchIcon size={64} strokeWidth={1} />
                              </div>
                              <div className="space-y-4">
                                <p className="text-3xl font-black text-gray-900 tracking-tighter">Synaptic Field Empty</p>
                                <p className="text-sm text-gray-400 font-medium leading-relaxed max-w-sm mx-auto uppercase tracking-widest text-[10px]">
                                   No entities identified in the cortex.
                                </p>
                              </div>
                              <button 
                                onClick={() => setIsAddModalOpen(true)}
                                className="bg-gray-900 text-white px-14 py-6 rounded-[2rem] text-[12px] font-black uppercase tracking-[0.25em] hover:bg-accent transition-all shadow-2xl hover:shadow-accent/40 active:scale-95 flex items-center gap-4"
                              >
                                 Initialize Capture
                              </button>
                            </div>
                          </div>
                        )}

                        {/* Load More Button */}
                        {hasMore && (
                          <div className="mt-20 flex justify-center pb-20">
                            <button 
                              onClick={loadMore}
                              disabled={loadingMore}
                              className="px-12 py-4 bg-white border border-gray-100 rounded-3xl text-[10px] font-black uppercase tracking-[0.3em] hover:bg-gray-100 transition-all shadow-xl shadow-gray-200/20 disabled:opacity-50 flex items-center gap-3"
                            >
                              {loadingMore ? (
                                <>
                                  <Loader2 className="animate-spin text-accent" size={16} />
                                  <span>Syncing...</span>
                                </>
                              ) : (
                                "Sync More Patterns"
                              )}
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          )}
        </main>
      </div>

  <AddThoughtModal 
    isOpen={isAddModalOpen} 
    onClose={() => setIsAddModalOpen(false)} 
    onSuccess={() => {
      setIsAddModalOpen(false);
      refresh();
    }}
  />

    <ArticleNoteModal
      isOpen={!!selectedArticleForNote}
      article={selectedArticleForNote}
      onClose={() => setSelectedArticleForNote(null)}
      onSuccess={() => refresh()}
    />

    {/* Synthesis Modal */}
    {selectedSynthesis && (
      <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 md:p-12 animate-in fade-in duration-300">
        <div className="absolute inset-0 bg-slate-900/60 backdrop-blur-xl" onClick={() => setSelectedSynthesis(null)} />
        <div className="relative bg-[var(--background)] w-full max-w-5xl max-h-[90vh] rounded-[4rem] shadow-2xl border border-[var(--border)] overflow-hidden flex flex-col animate-in zoom-in-95 duration-500">
          <div className="p-8 md:p-12 border-b border-[var(--border)] flex items-center justify-between bg-white/50 backdrop-blur-md">
            <div className="flex items-center gap-6">
              <div className="w-16 h-16 bg-accent rounded-[2rem] flex items-center justify-center text-white shadow-xl shadow-accent/20">
                <FileText size={32} />
              </div>
              <div>
                <h4 className="text-[10px] font-black uppercase tracking-[0.4em] text-accent mb-1">Intelligence Synthesis</h4>
                <h2 className="text-2xl font-black text-[var(--foreground)] tracking-tight">{selectedSynthesis.title}</h2>
              </div>
            </div>
            <button 
              onClick={() => setSelectedSynthesis(null)}
              className="w-12 h-12 rounded-2xl bg-slate-100 hover:bg-slate-200 transition-colors flex items-center justify-center text-slate-500"
            >
              <X size={24} />
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-8 md:p-16 custom-scrollbar">
            <div className="prose prose-slate prose-lg max-w-none dark:prose-invert">
              <ReactMarkdown>{selectedSynthesis.clean_text || selectedSynthesis.summary || "No synthesis content available."}</ReactMarkdown>
            </div>
          </div>
          <div className="p-8 border-t border-[var(--border)] bg-slate-50 flex items-center justify-between">
            <div className="flex gap-4">
              <span className="px-4 py-2 bg-white rounded-xl text-[10px] font-bold text-slate-500 uppercase tracking-widest border border-slate-100">
                {new Date(selectedSynthesis.created_at).toLocaleDateString()}
              </span>
            </div>
            <button 
              onClick={() => setSelectedSynthesis(null)}
              className="px-8 py-3 bg-slate-900 text-white rounded-2xl text-[10px] font-black uppercase tracking-[0.2em] hover:bg-accent transition-all"
            >
              Close Briefing
            </button>
          </div>
        </div>
      </div>
    )}

    <ChatInterface />

    {/* Error Toast */}
    {errorToast && (
      <div className="fixed bottom-8 left-1/2 -translate-x-1/2 z-50 bg-red-600 text-white px-6 py-3 rounded-2xl shadow-2xl flex items-center gap-3 animate-in fade-in slide-in-from-bottom-4 duration-300">
        <Zap size={18} className="fill-white" />
        <span className="font-medium text-sm">{errorToast}</span>
        <button onClick={() => setErrorToast(null)} className="ml-2 hover:opacity-70">
          <X size={16} />
        </button>
      </div>
    )}
  </div>
);
}

function FeedsList() {
  const { feeds, loading, deleteFeed, refresh: loadFeeds } = useFeeds();

  if (loading) return (
    <div className="col-span-full py-12 flex justify-center">
      <Loader2 className="animate-spin text-muted-foreground" size={20} />
    </div>
  );

  if (feeds.length === 0) return (
    <div className="col-span-full bg-white border border-muted/30 p-8 rounded-3xl text-center">
      <p className="text-xs font-bold text-muted-foreground uppercase tracking-widest">No active feed subscriptions</p>
    </div>
  );

  return (
    <>
      {feeds.map((feed) => (
        <div key={feed.id} className="bg-white border border-muted/30 p-6 rounded-3xl flex items-center justify-between group hover:border-emerald-200 transition-all shadow-sm">
          <div className="flex items-center gap-4 overflow-hidden">
            <div className="w-10 h-10 rounded-2xl bg-emerald-50 flex items-center justify-center text-emerald-500 shrink-0">
              <Globe size={18} />
            </div>
            <div className="overflow-hidden">
              <div className="text-xs font-black truncate">{feed.name}</div>
              <div className="text-[9px] font-bold text-muted-foreground truncate uppercase tracking-tighter">{feed.url}</div>
            </div>
          </div>
          <button 
            onClick={async () => {
              if (confirm("Remove this stream?")) {
                try {
                  await deleteFeed(feed.id);
                } catch (e: any) {
                  alert(e.message);
                }
              }
            }}
            className="w-8 h-8 rounded-xl flex items-center justify-center text-muted-foreground hover:text-red-500 hover:bg-red-50 transition-all opacity-0 group-hover:opacity-100"
          >
            <ChevronDown size={14} className="rotate-45" />
          </button>
        </div>
      ))}
    </>
  );
}
