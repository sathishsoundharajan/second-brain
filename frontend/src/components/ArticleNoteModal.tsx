
"use client";

import { useState, useEffect } from "react";
import { X, Save, MessageSquare, Loader2 } from "lucide-react";

interface ArticleNoteModalProps {
  isOpen: boolean;
  onClose: () => void;
  article: {
    id: number;
    title: string;
    notes?: string;
    tags?: string; // This comes from DB as JSON string, but we'll handle it
  } | null;
  onSuccess: () => void;
}

export function ArticleNoteModal({ isOpen, onClose, article, onSuccess }: ArticleNoteModalProps) {
  const [notes, setNotes] = useState("");
  const [tagsInput, setTagsInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [saveStatus, setSaveStatus] = useState<"idle" | "saving" | "saved">("idle");

  useEffect(() => {
    if (article) {
      setNotes(article.notes || "");
      try {
        const parsedTags = JSON.parse(article.tags || "[]");
        setTagsInput(Array.isArray(parsedTags) ? parsedTags.join(", ") : "");
      } catch (e) {
        setTagsInput("");
      }
      setSaveStatus("idle");
    }
  }, [article]);

  if (!isOpen || !article) return null;

  const handleSave = async () => {
    setLoading(true);
    setSaveStatus("saving");
    try {
      const tagsArray = tagsInput.split(",").map(t => t.trim()).filter(t => t !== "");
      const resp = await fetch(`http://localhost:8000/api/articles/${article.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ 
          notes,
          tags: JSON.stringify(tagsArray)
        }),
      });

      if (!resp.ok) throw new Error("Failed to save note");
      
      setSaveStatus("saved");
      onSuccess();
      setTimeout(onClose, 1000);
    } catch (err) {
      console.error(err);
      setSaveStatus("idle");
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async () => {
    try {
      const resp = await fetch(`http://localhost:8000/api/articles/${article.id}/export`);
      const data = await resp.json();
      
      const blob = new Blob([data.markdown], { type: "text/markdown" });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = data.filename;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Export failed:", err);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/20 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white w-full max-w-xl rounded-3xl shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
        <div className="p-8">
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-accent/10 rounded-2xl flex items-center justify-center text-accent">
                <MessageSquare size={22} />
              </div>
              <div>
                <h3 className="text-xl font-bold">Thought Annotation</h3>
                <p className="text-[10px] text-muted-foreground uppercase font-bold tracking-wider">Add your own insights to this curate</p>
              </div>
            </div>
            <button onClick={onClose} className="text-muted-foreground hover:text-accent transition-colors p-2">
              <X size={20} />
            </button>
          </div>

          <div className="mb-6">
            <div className="text-[9px] font-bold text-muted-foreground uppercase mb-2 tracking-widest px-1">Referencing</div>
            <div className="bg-muted/30 p-4 rounded-2xl border border-muted text-sm font-bold text-foreground">
              {article.title}
            </div>
          </div>

          <div className="space-y-6">
            <div>
              <label className="text-[10px] font-bold text-muted-foreground uppercase mb-2 block tracking-widest px-1">Cognitive Labels (Tags)</label>
              <input
                type="text"
                placeholder="tech, research, architecture..."
                className="w-full bg-muted/10 border border-muted rounded-2xl px-6 py-4 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/20 transition-all text-sm font-mono"
                value={tagsInput}
                onChange={(e) => setTagsInput(e.target.value)}
              />
              <p className="text-[9px] text-muted-foreground mt-2 px-1 uppercase tracking-tighter">Comma-separated values for neural categorization</p>
            </div>

            <div>
              <label className="text-[10px] font-bold text-muted-foreground uppercase mb-2 block tracking-widest px-1">Deep Insight (Notes)</label>
              <textarea
                autoFocus
                placeholder="What did you think about this? Why is it relevant to your Second Brain?"
                className="w-full h-40 bg-muted/10 border border-muted rounded-2xl p-6 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/20 transition-all text-sm font-mono leading-relaxed"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            <div className="flex flex-col gap-4">
              <div className="flex gap-4">
                <button
                  type="button"
                  onClick={onClose}
                  className="flex-1 px-6 py-4 rounded-2xl text-xs font-bold text-muted-foreground border border-muted hover:bg-muted/50 transition-colors"
                  disabled={loading}
                >
                  Discard
                </button>
                <button
                  onClick={handleSave}
                  disabled={loading || saveStatus === "saved"}
                  className="flex-[2] bg-accent text-white px-6 py-4 rounded-2xl text-xs font-bold hover:bg-accent/90 transition-all shadow-lg shadow-accent/20 disabled:opacity-50 disabled:shadow-none flex items-center justify-center gap-2"
                >
                  {saveStatus === "saving" ? (
                    <Loader2 className="animate-spin" size={16} />
                  ) : saveStatus === "saved" ? (
                    <Save size={16} className="text-white" />
                  ) : (
                    <Save size={16} />
                  )}
                  {saveStatus === "saving" ? "Saving Analysis..." : saveStatus === "saved" ? "Insight Saved" : "Save to Brain"}
                </button>
              </div>

              <button
                onClick={handleExport}
                className="w-full px-6 py-4 rounded-2xl text-[10px] font-black uppercase tracking-[0.2em] text-accent bg-accent/5 border border-accent/20 hover:bg-accent/10 transition-all flex items-center justify-center gap-3"
              >
                Download as Markdown
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
