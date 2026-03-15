import { Plus, Bell, Search, User, Zap, Brain, Loader2, CheckCircle2, Menu } from "lucide-react";
import { useEffect, useState, useCallback, useRef } from "react";
import { useTheme } from "@/context/ThemeProvider";
import { fetchStats } from "@/lib/api";

interface TopBarProps {
  onSearch: (query: string) => void;
  onAddClick: () => void;
  searchQuery: string;
  searchType: 'keyword' | 'semantic';
  onSearchTypeChange: (type: 'keyword' | 'semantic') => void;
  onMenuClick?: () => void;
}

interface Stats {
  total: number;
  unread: number;
  pending_queue: number;
  starred: number;
}

export function TopBar({ onSearch, onAddClick, searchQuery, searchType, onSearchTypeChange, onMenuClick }: TopBarProps) {
  const { theme } = useTheme();
  const [stats, setStats] = useState<Stats | null>(null);
  const [showNotifications, setShowNotifications] = useState(false);
  const notificationRef = useRef<HTMLDivElement>(null);

  const loadStats = useCallback(async () => {
    try {
      const data = await fetchStats();
      setStats(data);
    } catch (err) {
      console.error("Failed to load stats:", err);
    }
  }, []);

  useEffect(() => {
    loadStats();
    const interval = setInterval(loadStats, 30000); // Poll every 30s
    return () => clearInterval(interval);
  }, [loadStats]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (notificationRef.current && !notificationRef.current.contains(event.target as Node)) {
        setShowNotifications(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const hasNotifications = stats && (stats.unread > 0 || stats.pending_queue > 0);

  return (
    <header className="h-16 md:h-20 bg-card border-b border-border flex items-center justify-between px-4 md:px-8 sticky top-0 z-40 transition-colors duration-300">
      <div className="flex items-center gap-4">
        <button 
          onClick={onMenuClick}
          className="md:hidden p-2 text-muted-foreground hover:text-accent transition-colors"
        >
          <Menu size={24} />
        </button>
        <h1 className="text-lg md:text-xl font-bold tracking-tight text-foreground truncate max-w-[120px] md:max-w-none">Second Brain</h1>
      </div>

      <div className="flex-1 max-w-2xl mx-4 md:mx-12 hidden xs:block">
        <div className="relative group">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-muted-foreground group-focus-within:text-accent transition-colors" size={18} />
          <input
            id="search-input"
            type="text"
            placeholder="Search across all thoughts, articles, and notes..."
            className="w-full bg-background border border-border rounded-full py-2.5 pl-12 pr-6 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/20 transition-all text-sm text-foreground"
            value={searchQuery}
            onChange={(e) => onSearch(e.target.value)}
          />
          <div className="absolute right-12 top-1/2 -translate-y-1/2 flex items-center gap-1 border-l border-border pl-3">
            <button 
              onClick={() => onSearchTypeChange(searchType === 'keyword' ? 'semantic' : 'keyword')}
              className={`flex items-center gap-1.5 px-2 py-1 rounded-md text-[10px] font-bold transition-all ${
                searchType === 'semantic' 
                  ? 'bg-accent/10 text-accent' 
                  : 'text-muted-foreground hover:bg-muted'
              }`}
            >
              {searchType === 'semantic' ? <Zap size={12} className="fill-current" /> : <Search size={12} />}
              {searchType === 'semantic' ? 'SEMANTIC' : 'KEYWORD'}
            </button>
          </div>
          <div className="absolute right-4 top-1/2 -translate-y-1/2 text-[10px] bg-muted px-1.5 py-0.5 rounded text-muted-foreground font-mono">
            ⌘ K
          </div>
        </div>
      </div>

      <div className="flex items-center gap-6">
        <button 
          onClick={onAddClick}
          className="bg-accent text-white w-10 h-10 md:w-auto md:px-5 md:py-2 rounded-full text-sm font-bold flex items-center justify-center md:gap-2 hover:bg-accent/90 transition-all shadow-lg shadow-accent/20 active:scale-95"
        >
          <Plus size={16} strokeWidth={2.5} />
          <span className="hidden md:inline">Add thought</span>
        </button>
        
        <div className="relative" ref={notificationRef}>
          <button 
            className={`text-muted-foreground hover:text-accent transition-colors relative active:scale-95 transition-transform ${showNotifications ? 'text-accent' : ''}`}
            onClick={() => setShowNotifications(!showNotifications)}
          >
            <Bell size={20} strokeWidth={1.5} />
            {hasNotifications && (
              <div className="absolute -top-1 -right-1 flex items-center justify-center min-w-[15px] h-[15px] bg-accent text-white text-[9px] font-bold rounded-full px-1 border border-card shadow-lg">
                {(stats.unread + stats.pending_queue) > 9 ? "9+" : stats.unread + stats.pending_queue}
              </div>
            )}
          </button>

          {showNotifications && (
            <div className="absolute right-0 mt-4 w-72 bg-card border border-border rounded-2xl shadow-2xl p-4 animate-in fade-in slide-in-from-top-2 duration-200">
              <div className="mb-4 flex items-center justify-between">
                <h3 className="text-[10px] font-black uppercase tracking-widest text-muted-foreground">Intelligence Feed</h3>
                {stats?.pending_queue === 0 && <CheckCircle2 size={12} className="text-green-500" />}
              </div>
              
              <div className="space-y-4">
                {stats?.unread ? (
                  <div className="flex items-start gap-3 p-3 bg-accent/5 rounded-xl border border-accent/10">
                    <div className="mt-0.5 p-1.5 bg-accent/20 rounded-lg text-accent">
                      <Brain size={14} />
                    </div>
                    <div>
                      <div className="text-[11px] font-bold text-foreground">{stats.unread} New Insights</div>
                      <div className="text-[10px] text-muted-foreground">Unread articles pending review in your inbox.</div>
                    </div>
                  </div>
                ) : null}

                {stats?.pending_queue ? (
                  <div className="flex items-start gap-3 p-3 bg-blue-500/5 rounded-xl border border-blue-500/10">
                    <div className="mt-0.5 p-1.5 bg-blue-500/20 rounded-lg text-blue-500">
                      <Loader2 size={14} className="animate-spin" />
                    </div>
                    <div>
                      <div className="text-[11px] font-bold text-foreground">Processing Hive</div>
                      <div className="text-[10px] text-muted-foreground">{stats.pending_queue} items currently being analyzed by AI agents.</div>
                    </div>
                  </div>
                ) : (
                  <div className="py-2 text-center text-[10px] text-muted-foreground font-medium italic">
                    All neural networks idle. Cogito, ergo sum.
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        <div className="w-10 h-10 rounded-full bg-muted border border-border overflow-hidden cursor-pointer hover:border-accent transition-colors hidden sm:block">
          <div className="w-full h-full flex items-center justify-center bg-muted">
             <User size={20} className="text-muted-foreground" />
          </div>
        </div>
      </div>
    </header>
  );
}
