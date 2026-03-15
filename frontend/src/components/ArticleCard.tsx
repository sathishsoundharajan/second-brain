
import { MoreHorizontal, ExternalLink, MessageSquare, BookOpen } from "lucide-react";

interface ArticleCardProps {
  title: string;
  summary: string;
  url: string;
  tags: string[];
  date: string;
  source: string;
  platform?: string;
  notes?: string;
  isRead?: boolean;
  isStarred?: boolean;
  thumbnail?: string;
  thematicLabel?: string;
  onAddNote?: () => void;
  onToggleRead?: () => void;
  onToggleStar?: () => void;
  onDelete?: () => void;
  onViewSynthesis?: (url: string) => void;
}

export function ArticleCard({ 
  title, summary, url, tags, date, source, platform, notes, 
  isRead, isStarred, thematicLabel, onAddNote, onToggleRead, onToggleStar, onDelete,
  onViewSynthesis
}: ArticleCardProps) {
  const isSynthesis = url?.startsWith('synthesis://') ?? false;
  return (
    <div className="bg-card border border-muted rounded-2xl p-6 transition-all hover:border-accent hover:shadow-xl hover:shadow-accent/5 group h-fit mb-6 break-inside-avoid-column">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">{date}</span>
          {thematicLabel && thematicLabel !== "null" && (
            <span className="text-[9px] font-black bg-accent/5 text-accent/70 px-2.5 py-1 rounded-lg uppercase tracking-[0.2em] border border-accent/10 backdrop-blur-sm">
              {thematicLabel}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 md:opacity-0 md:group-hover:opacity-100 transition-opacity">
          <button 
            onClick={(e) => { e.preventDefault(); onToggleStar?.(); }}
            className={`p-1.5 rounded-lg transition-colors ${isStarred ? 'text-amber-500 bg-amber-500/10' : 'text-muted-foreground hover:text-amber-500 hover:bg-amber-500/10'}`}
            title={isStarred ? "Unstar" : "Star"}
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill={isStarred ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"></polygon></svg>
          </button>
          <button 
            onClick={(e) => { e.preventDefault(); onToggleRead?.(); }}
            className={`p-1.5 rounded-lg transition-colors ${isRead ? 'text-emerald-500 bg-emerald-500/10' : 'text-muted-foreground hover:text-emerald-500 hover:bg-emerald-500/10'}`}
            title={isRead ? "Mark Unread" : "Mark Read"}
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>
          </button>
          <button 
            onClick={(e) => { e.preventDefault(); if(confirm('Delete this thought permanently?')) onDelete?.(); }}
            className="p-1.5 rounded-lg text-muted-foreground hover:text-red-500 hover:bg-red-500/10 transition-colors"
            title="Delete"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path><line x1="10" y1="11" x2="10" y2="17"></line><line x1="14" y1="11" x2="14" y2="17"></line></svg>
          </button>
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
        {isSynthesis ? (
          <button 
            onClick={() => onViewSynthesis?.(url)}
            className="text-[10px] font-bold text-accent hover:text-accent/80 flex items-center gap-1.5 uppercase tracking-wide transition-colors"
          >
            <BookOpen size={12} />
            Read Synthesis
          </button>
        ) : (
          <a 
            href={url} 
            target="_blank" 
            rel="noopener noreferrer"
            className="text-[10px] font-bold text-muted-foreground hover:text-accent flex items-center gap-1.5 uppercase tracking-wide transition-colors"
          >
            <ExternalLink size={12} />
            Full article
          </a>
        )}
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
