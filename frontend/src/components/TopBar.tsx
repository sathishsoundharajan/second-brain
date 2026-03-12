
import { Plus, Bell, Search, User } from "lucide-react";

interface TopBarProps {
  onSearch: (query: string) => void;
  onAddClick: () => void;
  searchQuery: string;
}

export function TopBar({ onSearch, onAddClick, searchQuery }: TopBarProps) {
  return (
    <header className="h-20 bg-background border-b border-muted flex items-center justify-between px-8 sticky top-0 z-40">
      <div className="flex items-center gap-4">
        <h1 className="text-xl font-bold tracking-tight">Second Brain</h1>
      </div>

      <div className="flex-1 max-w-2xl mx-12">
        <div className="relative group">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-muted-foreground group-focus-within:text-accent transition-colors" size={18} />
          <input
            type="text"
            placeholder="Search across all thoughts, articles, and notes..."
            className="w-full bg-white border border-muted rounded-full py-2.5 pl-12 pr-6 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/20 transition-all text-sm"
            value={searchQuery}
            onChange={(e) => onSearch(e.target.value)}
          />
          <div className="absolute right-4 top-1/2 -translate-y-1/2 text-[10px] bg-muted px-1.5 py-0.5 rounded text-muted-foreground font-mono">
            ⌘ K
          </div>
        </div>
      </div>

      <div className="flex items-center gap-6">
        <button 
          onClick={onAddClick}
          className="bg-accent text-white px-5 py-2 rounded-full text-sm font-bold flex items-center gap-2 hover:bg-accent/90 transition-all shadow-lg shadow-accent/20"
        >
          <Plus size={16} strokeWidth={2.5} />
          Add thought
        </button>
        <button 
          className="text-muted-foreground hover:text-accent transition-colors relative active:scale-95 transition-transform"
          onClick={() => alert("Notifications feature coming soon!")}
        >
          <Bell size={20} strokeWidth={1.5} />
          <div className="absolute top-0 right-0 w-2 h-2 bg-accent rounded-full border-2 border-background" />
        </button>
        <div className="w-10 h-10 rounded-full bg-muted border border-muted overflow-hidden cursor-pointer hover:border-accent transition-colors">
          <div className="w-full h-full flex items-center justify-center bg-gray-200">
             <User size={20} className="text-gray-400" />
          </div>
        </div>
      </div>
    </header>
  );
}
