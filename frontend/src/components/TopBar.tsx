import { Plus, Bell, Search, User, Zap, Brain } from "lucide-react";
import { useEffect, useState } from "react";

interface TopBarProps {
  onSearch: (query: string) => void;
  onAddClick: () => void;
  searchQuery: string;
  searchType: 'keyword' | 'semantic';
  onSearchTypeChange: (type: 'keyword' | 'semantic') => void;
}

export function TopBar({ onSearch, onAddClick, searchQuery, searchType, onSearchTypeChange }: TopBarProps) {
  const [currentTheme, setCurrentTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    const updateTheme = () => {
      const theme = document.documentElement.getAttribute("data-theme") as "light" | "dark";
      setCurrentTheme(theme || "light");
    };
    updateTheme();
    const observer = new MutationObserver(updateTheme);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);

  return (
    <header className="h-20 bg-card border-b border-border flex items-center justify-between px-8 sticky top-0 z-40 transition-colors duration-300">
      <div className="flex items-center gap-4">
        <h1 className="text-xl font-bold tracking-tight text-foreground">Second Brain</h1>
      </div>

      <div className="flex-1 max-w-2xl mx-12">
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
          className="bg-accent text-white px-5 py-2 rounded-full text-sm font-bold flex items-center gap-2 hover:bg-accent/90 transition-all shadow-lg shadow-accent/20 active:scale-95"
        >
          <Plus size={16} strokeWidth={2.5} />
          Add thought
        </button>
        <button 
          className="text-muted-foreground hover:text-accent transition-colors relative active:scale-95 transition-transform"
          onClick={() => alert("Notifications feature coming soon!")}
        >
          <Bell size={20} strokeWidth={1.5} />
          <div className="absolute top-0 right-0 w-2 h-2 bg-accent rounded-full border-2 border-card" />
        </button>
        <div className="w-10 h-10 rounded-full bg-muted border border-border overflow-hidden cursor-pointer hover:border-accent transition-colors">
          <div className="w-full h-full flex items-center justify-center bg-muted">
             <User size={20} className="text-muted-foreground" />
          </div>
        </div>
      </div>
    </header>
  );
}
