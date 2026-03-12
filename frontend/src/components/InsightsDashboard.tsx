
"use client";

import { useEffect, useState } from "react";
import { fetchInsights } from "@/lib/api";
import { Zap, TrendingUp, Anchor, Compass, Loader2, Network } from "lucide-react";

interface InsightData {
  most_central?: {
    name: string;
    type: string;
    score: number;
  };
  trending_this_week?: Array<{
    name: string;
    type: string;
    count: number;
  }>;
  isolated_nodes?: Array<{
    name: string;
    type: string;
  }>;
}

export function InsightsDashboard() {
  const [data, setData] = useState<InsightData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const resp = await fetchInsights();
        setData(resp.insights);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  if (loading) {
    return (
      <div className="py-20 flex flex-col items-center justify-center gap-6">
        <Loader2 className="animate-spin text-accent" size={48} />
        <p className="text-[10px] font-black uppercase tracking-[0.4em] text-gray-400">Synthesizing Neural Patterns...</p>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="py-20 text-center border-2 border-dashed border-border rounded-[3rem] bg-card/50">
        <p className="text-sm font-bold text-muted-foreground italic">"The brain requires more data to form topological insights."</p>
        <p className="text-[9px] uppercase tracking-widest mt-2 font-black text-muted-foreground/50">Run nightly analysis to generate intelligence</p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-8 animate-in fade-in slide-in-from-bottom-10 duration-1000">
      {/* Most Central Node */}
      {data.most_central && (
        <div className="bg-card border border-border rounded-[3rem] p-10 shadow-xl shadow-foreground/5 relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-32 h-32 bg-accent/5 rounded-bl-[5rem] -mr-10 -mt-10 group-hover:scale-110 transition-transform duration-700" />
          <div className="relative z-10">
            <div className="w-12 h-12 bg-accent/10 rounded-2xl flex items-center justify-center text-accent mb-8">
              <Anchor size={24} />
            </div>
            <h4 className="text-[11px] font-black uppercase tracking-[0.4em] text-muted-foreground mb-2">Primary Synapse</h4>
            <h3 className="text-4xl font-black tracking-tighter text-foreground mb-4">{data.most_central.name}</h3>
            <p className="text-xs text-muted-foreground font-medium leading-relaxed">
              This {data.most_central.type} is the gravitational center of your current knowledge web, bridging the most disparate clusters.
            </p>
          </div>
        </div>
      )}

      {/* Trending Topics */}
      <div className="bg-card border border-border rounded-[3rem] p-10 shadow-xl shadow-foreground/5 md:col-span-2">
        <div className="flex items-center gap-4 mb-10">
          <div className="w-12 h-12 bg-blue-500/10 rounded-2xl flex items-center justify-center text-blue-500">
            <TrendingUp size={24} />
          </div>
          <div>
            <h4 className="text-[11px] font-black uppercase tracking-[0.4em] text-muted-foreground">Trending Intelligence</h4>
            <p className="text-[10px] font-bold text-foreground uppercase tracking-widest">Rapidly Expanding Clusters</p>
          </div>
        </div>
        
        <div className="space-y-6">
          {data.trending_this_week?.map((item, idx) => (
            <div key={idx} className="flex items-center justify-between group">
              <div className="flex items-center gap-6">
                <span className="text-xl font-black text-muted-foreground/20 group-hover:text-accent transition-colors">0{idx + 1}</span>
                <div>
                  <p className="text-sm font-black text-foreground tracking-tight">{item.name}</p>
                  <p className="text-[9px] font-bold uppercase tracking-widest text-muted-foreground">{item.type}</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <div className="h-1.5 w-32 bg-muted rounded-full overflow-hidden">
                  <div 
                    className="h-full bg-accent rounded-full animate-in slide-in-from-left duration-1000" 
                    style={{ width: `${(item.count / (data.trending_this_week?.[0].count || 1)) * 100}%` }} 
                  />
                </div>
                <span className="text-[10px] font-black text-foreground">{item.count}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Knowledge Gaps / Isolated Nodes */}
      <div className="bg-foreground rounded-[3rem] p-10 shadow-2xl shadow-foreground/10 md:col-span-3">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-8 mb-12">
          <div className="flex items-center gap-6">
            <div className="w-12 h-12 bg-background/20 rounded-2xl flex items-center justify-center text-accent">
              <Compass size={24} />
            </div>
            <div>
              <h4 className="text-[11px] font-black uppercase tracking-[0.4em] text-accent">Knowledge Frontiers</h4>
              <p className="text-xs font-medium text-background/60">Isolated information fragments waiting for connection.</p>
            </div>
          </div>
          <button className="px-8 py-3 bg-background text-foreground rounded-2xl text-[10px] font-black uppercase tracking-[0.2em] hover:bg-accent hover:text-white transition-all whitespace-nowrap">
            Map New Links
          </button>
        </div>

        <div className="flex flex-wrap gap-4">
          {data.isolated_nodes?.map((node, idx) => (
            <div key={idx} className="px-6 py-3 bg-background/5 border border-background/10 rounded-2xl group hover:border-accent hover:bg-accent/5 transition-all cursor-pointer">
              <div className="flex items-center gap-3">
                <Network size={14} className="text-background/40 group-hover:text-accent" />
                <span className="text-xs font-bold text-background/70 group-hover:text-white">{node.name}</span>
              </div>
            </div>
          ))}
          {(!data.isolated_nodes || data.isolated_nodes.length === 0) && (
            <p className="text-sm font-medium text-background/40 italic">"No isolated nodes detected. Your knowledge base is peer-integrated."</p>
          )}
        </div>
      </div>
    </div>
  );
}
