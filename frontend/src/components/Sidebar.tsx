
import { Inbox, LayoutGrid, Tags, Search, Settings, HelpCircle, LogOut, Zap, Network } from "lucide-react";

interface SidebarProps {
  onNavigate?: (id: string) => void;
  activeId?: string;
}

const navItems = [
  { icon: Inbox, label: "Inbox", id: "inbox" },
  { icon: LayoutGrid, label: "Collects", id: "collects" },
  { icon: Tags, label: "Tags", id: "tags" },
  { icon: Network, label: "Knowledge Map", id: "graph" },
  { icon: Zap, label: "Insights", id: "insights" },
];

const bottomItems = [
  { icon: HelpCircle, label: "Help", id: "help" },
  { icon: Settings, label: "Settings", id: "settings" },
];

export function Sidebar({ onNavigate, activeId = "inbox" }: SidebarProps) {
  return (
    <aside className="w-16 md:w-20 border-r border-border bg-card h-screen sticky top-0 flex flex-col items-center py-8 z-50 transition-colors duration-300">
      <div className="mb-12">
        <div 
          className="w-10 h-10 bg-accent rounded-xl flex items-center justify-center text-white shadow-lg shadow-accent/20 cursor-pointer hover:scale-105 active:scale-95 transition-transform"
          onClick={() => onNavigate?.("inbox")}
        >
          <span className="font-bold text-xl">S</span>
        </div>
      </div>

      <nav className="flex-1 flex flex-col gap-8">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => onNavigate?.(item.id)}
            className={`group relative flex items-center justify-center w-12 h-12 rounded-2xl transition-all ${
              activeId === item.id 
                ? "bg-accent/10 text-accent" 
                : "text-muted-foreground hover:bg-muted/50 hover:text-foreground"
            }`}
          >
            <item.icon size={22} strokeWidth={activeId === item.id ? 2.5 : 2} />
            
            {/* Tooltip */}
            <div className="absolute left-full ml-4 px-3 py-1.5 bg-foreground text-white text-[10px] font-bold rounded-lg opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all whitespace-nowrap z-[60]">
              {item.label}
            </div>

            {/* Active Indicator */}
            {activeId === item.id && (
              <div className="absolute left-0 w-1 h-6 bg-accent rounded-r-full" />
            )}
          </button>
        ))}
      </nav>

      <div className="flex flex-col gap-8 pb-4">
        {bottomItems.map((item) => (
          <button
            key={item.id}
            onClick={() => onNavigate?.(item.id)}
            className={`group relative flex items-center justify-center w-10 h-10 rounded-xl transition-all ${
              activeId === item.id ? "text-accent bg-accent/5" : "text-muted-foreground hover:text-foreground hover:bg-muted/50"
            }`}
          >
            <item.icon size={20} strokeWidth={activeId === item.id ? 2.5 : 1.5} />
            <div className="absolute left-full ml-4 px-3 py-1.5 bg-foreground text-white text-[10px] font-bold rounded-lg opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all whitespace-nowrap z-[60]">
              {item.label}
            </div>
          </button>
        ))}
        <button 
          className="text-muted-foreground hover:text-red-500 transition-colors flex items-center justify-center w-10 h-10"
          onClick={() => alert("Logging out...")}
        >
          <LogOut size={20} strokeWidth={1.5} />
        </button>
      </div>
    </aside>
  );
}
