
import { MoreHorizontal, ExternalLink, MessageSquare } from "lucide-react";

interface ArticleCardProps {
  title: string;
  summary: string;
  url: string;
  tags: string[];
  date: string;
  source: string;
  platform?: string;
  notes?: string;
  onAddNote?: () => void;
}

export function ArticleCard({ title, summary, url, tags, date, source, platform, notes, onAddNote }: ArticleCardProps) {
  return (
    <div className="bg-card border border-muted rounded-2xl p-6 transition-all hover:border-accent hover:shadow-xl hover:shadow-accent/5 group h-fit mb-6 break-inside-avoid-column">
      <div className="flex items-center justify-between mb-4">
        <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">{date}</span>
        <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
           <button className="text-muted-foreground hover:text-accent p-1">
            <MoreHorizontal size={16} />
          </button>
        </div>
      </div>

      <h3 className="text-base font-bold mb-3 leading-snug group-hover:text-accent transition-colors">
        {title}
      </h3>

      <p className="text-xs text-muted-foreground leading-relaxed mb-6 line-clamp-3">
        {summary}
      </p>

      <div className="flex items-center gap-2 mb-6">
        <span className="text-[10px] bg-muted px-2.5 py-1 rounded text-muted-foreground">Source: {source}</span>
        {platform && (
          <span className="text-[10px] bg-muted px-2.5 py-1 rounded text-muted-foreground">{platform}</span>
        )}
      </div>

      <div className="flex flex-wrap gap-1.5 mb-6">
        {tags.map((tag) => (
          <span key={tag} className="text-[10px] font-semibold text-accent/80 hover:text-accent cursor-pointer transition-colors bg-accent/5 px-2 py-0.5 rounded">
            #{tag}
          </span>
        ))}
      </div>

      {notes && (
        <div className="mb-6 bg-accent/5 border-l-2 border-accent p-4 rounded-r-xl">
          <div className="flex items-center gap-2 mb-2 text-accent">
            <MessageSquare size={12} strokeWidth={3} />
            <span className="text-[9px] font-black uppercase tracking-widest">Personal Thought</span>
          </div>
          <p className="text-[11px] text-foreground font-medium italic leading-relaxed">
            "{notes}"
          </p>
        </div>
      )}

      <div className="flex items-center justify-between border-t border-muted pt-4">
        <a 
          href={url} 
          target="_blank" 
          rel="noopener noreferrer"
          className="text-[10px] font-bold text-muted-foreground hover:text-accent flex items-center gap-1.5 uppercase tracking-wide transition-colors"
        >
          <ExternalLink size={12} />
          Full article
        </a>
        <button 
          onClick={onAddNote}
          className="bg-accent/10 text-accent px-4 py-1.5 rounded-full text-[10px] font-bold hover:bg-accent hover:text-white transition-all active:scale-95"
        >
          Add to thought
        </button>
      </div>
    </div>
  );
}
