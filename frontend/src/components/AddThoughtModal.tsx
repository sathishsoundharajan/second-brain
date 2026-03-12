
"use client";

import { useState } from "react";
import { X, Link as LinkIcon, Type, Plus, Loader2 } from "lucide-react";

interface AddThoughtModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function AddThoughtModal({ isOpen, onClose, onSuccess }: AddThoughtModalProps) {
  const [url, setUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [tagsInput, setTagsInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const tagsArray = tagsInput.split(",").map(t => t.trim()).filter(t => t !== "");
      const resp = await fetch("http://localhost:8000/api/articles", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ 
          url, 
          source: "web_frontend",
          notes,
          tags: JSON.stringify(tagsArray)
        }),
      });

      if (!resp.ok) throw new Error("Failed to save thought");
      
      const data = await resp.json();
      if (data.duplicate) {
        setError("This thought is already in your brain.");
      } else {
        onSuccess();
        setUrl("");
        setNotes("");
        setTagsInput("");
        onClose();
      }
    } catch (err) {
      setError("Something went wrong. Please check your connection.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/20 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white w-full max-w-lg rounded-3xl shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
        <div className="p-8">
          <div className="flex items-center justify-between mb-8">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-accent rounded-2xl flex items-center justify-center text-white">
                <Plus size={24} />
              </div>
              <div>
                <h3 className="text-xl font-bold">Capture Thought</h3>
                <p className="text-[10px] text-muted-foreground uppercase font-bold tracking-wider">Add a new link to your Second Brain</p>
              </div>
            </div>
            <button onClick={onClose} className="text-muted-foreground hover:text-accent transition-colors p-2">
              <X size={20} />
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-6">
            <div>
              <label className="text-[10px] font-bold text-muted-foreground uppercase mb-2 block tracking-widest">Article or Video URL</label>
              <div className="relative group">
                <LinkIcon className="absolute left-4 top-1/2 -translate-y-1/2 text-muted-foreground group-focus-within:text-accent transition-colors" size={18} />
                <input
                  autoFocus
                  type="url"
                  placeholder="https://example.com/insight"
                  className="w-full bg-muted/30 border border-muted rounded-2xl py-4 pl-12 pr-6 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/20 transition-all text-sm font-mono"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  required
                />
              </div>
              {error && <p className="text-accent text-[10px] mt-2 font-bold px-4">{error}</p>}
            </div>

            <div>
              <label className="text-[10px] font-bold text-muted-foreground uppercase mb-2 block tracking-widest px-1">Initial Labels (Tags)</label>
              <input
                type="text"
                placeholder="tech, research, architecture..."
                className="w-full bg-muted/30 border border-muted rounded-2xl px-6 py-4 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/20 transition-all text-sm font-mono"
                value={tagsInput}
                onChange={(e) => setTagsInput(e.target.value)}
              />
            </div>

            <div>
              <label className="text-[10px] font-bold text-muted-foreground uppercase mb-2 block tracking-widest px-1">Initial Thought (Note)</label>
              <textarea
                placeholder="Why are you saving this? Any immediate insights?"
                className="w-full h-24 bg-muted/30 border border-muted rounded-2xl p-6 focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/20 transition-all text-sm font-mono leading-relaxed"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            <div className="bg-muted/20 p-4 rounded-2xl border border-muted border-dashed">
              <p className="text-[10px] text-muted-foreground leading-relaxed italic text-center">
                Our AI agents will automatically extract content, generate summaries, and map connections in your knowledge graph once captured.
              </p>
            </div>

            <div className="flex gap-4">
              <button
                type="button"
                onClick={onClose}
                className="flex-1 px-6 py-4 rounded-2xl text-xs font-bold text-muted-foreground border border-muted hover:bg-muted/50 transition-colors"
              >
                Cancel
              </button>
              <button
                disabled={loading || !url}
                className="flex-[2] bg-accent text-white px-6 py-4 rounded-2xl text-xs font-bold hover:bg-accent/90 transition-all shadow-lg shadow-accent/20 disabled:opacity-50 disabled:shadow-none flex items-center justify-center gap-2"
              >
                {loading ? <Loader2 className="animate-spin" size={16} /> : <Plus size={16} />}
                {loading ? "Capturing..." : "Add to Brain"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
