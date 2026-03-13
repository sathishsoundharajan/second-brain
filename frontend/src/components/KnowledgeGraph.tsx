
"use client";

import { useEffect, useRef, useState } from "react";
import * as d3 from "d3";
import { fetchGraphData, shareCluster } from "@/lib/api";

interface GraphNode extends d3.SimulationNodeDatum {
  id: string;
  name: string;
  type: string;
  count: number;
  cluster_id?: number;
  thematic_label?: string;
  x?: number;
  y?: number;
  fx?: number | null;
  fy?: number | null;
}

interface GraphLink extends d3.SimulationLinkDatum<GraphNode> {
  source: string | GraphNode;
  target: string | GraphNode;
  weight: number;
  type?: string;
}

interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

const CLUSTER_COLORS = [
  "#6366f1", "#ec4899", "#f59e0b", "#10b981", "#3b82f6", 
  "#8b5cf6", "#f43f5e", "#06b6d4", "#84cc16", "#ef4444"
];

const TYPE_COLORS: Record<string, string> = {
  tool: "#FF5C39",
  concept: "#171717",
  person: "#000000",
  article: "#ffffff", // Default for articles, will be overridden by cluster colors
};

export function KnowledgeGraph({ 
  tag, 
  platform,
  onNodeClick
}: { 
  tag?: string; 
  platform?: string;
  onNodeClick?: (name: string) => void;
}) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [data, setData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      setLoading(true);
      try {
        const graphData = await fetchGraphData({ tag, platform, includeArticles: true });
        setData(graphData);
      } catch (error) {
        console.error("Failed to fetch graph data:", error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [tag, platform]);

  useEffect(() => {
    if (!svgRef.current || !data) return;

    const width = svgRef.current.clientWidth;
    const height = svgRef.current.clientHeight || 500;

    const svg = d3.select(svgRef.current)
      .attr("viewBox", [0, 0, width, height]);

    svg.selectAll("*").remove();

    const simulation = d3.forceSimulation<GraphNode>(data.nodes)
      .force("link", d3.forceLink<GraphNode, GraphLink>(data.links).id((d) => d.id).distance((d: any) => d.type === 'article_entity_link' ? 50 : 100))
      .force("charge", d3.forceManyBody().strength(-300))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force("collision", d3.forceCollide<GraphNode>().radius((d) => Math.sqrt(d.count) * 4 + 15));

    const g = svg.append("g");

    const link = g.append("g")
      .selectAll("line")
      .data(data.links)
      .join("line")
      .attr("stroke", (d: any) => d.type === 'article_entity_link' ? "#f1f5f9" : "#E5E5E5")
      .attr("stroke-opacity", (d: any) => d.type === 'article_entity_link' ? 0.3 : 0.6)
      .attr("stroke-width", (d) => Math.sqrt(d.weight) + 0.5)
      .attr("stroke-dasharray", (d: any) => d.type === 'article_entity_link' ? "4 4" : "none");

    const node = g.append("g")
      .selectAll("g")
      .data(data.nodes)
      .join("g")
      .attr("class", "cursor-pointer")
      .call(drag(simulation) as any)
      .on("click", (event, d) => setSelectedNode(d));

    node.append("circle")
      .attr("r", (d) => d.type === 'article' ? 6 : Math.sqrt(d.count) * 4 + 4)
      .attr("fill", (d) => {
        if (d.type === 'article' && d.cluster_id !== null && d.cluster_id !== undefined) {
          return CLUSTER_COLORS[d.cluster_id % CLUSTER_COLORS.length];
        }
        return TYPE_COLORS[d.type] || "#737373";
      })
      .attr("stroke", (d) => d.type === 'article' ? "rgba(255,255,255,0.5)" : "#fff")
      .attr("stroke-width", (d) => d.type === 'article' ? 1 : 2)
      .attr("class", (d) => d.type === 'article' ? "animate-pulse" : "");

    node.append("text")
      .attr("dy", (d) => (d.type === 'article' ? 14 : Math.sqrt(d.count) * 4 + 16))
      .attr("text-anchor", "middle")
      .attr("font-size", (d) => d.type === 'article' ? "8px" : "10px")
      .attr("font-weight", (d) => d.type === 'article' ? "400" : "600")
      .attr("fill", (d) => d.type === 'article' ? "#94a3b8" : "currentColor")
      .text((d) => d.name.length > 20 ? d.name.substring(0, 17) + "..." : d.name);

    simulation.on("tick", () => {
      link
        .attr("x1", (d: any) => d.source.x)
        .attr("y1", (d: any) => d.source.y)
        .attr("x2", (d: any) => d.target.x)
        .attr("y2", (d: any) => d.target.y);

      node.attr("transform", (d: any) => `translate(${d.x},${d.y})`);
    });

    const zoom = d3.zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.5, 5])
      .on("zoom", (event) => g.attr("transform", event.transform));

    svg.call(zoom);

    function drag(simulation: d3.Simulation<GraphNode, undefined>) {
      function dragstarted(event: any) {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        event.subject.fx = event.subject.x;
        event.subject.fy = event.subject.y;
      }

      function dragged(event: any) {
        event.subject.fx = event.x;
        event.subject.fy = event.y;
      }

      function dragended(event: any) {
        if (!event.active) simulation.alphaTarget(0);
        event.subject.fx = null;
        event.subject.fy = null;
      }

      return d3.drag()
        .on("start", dragstarted)
        .on("drag", dragged)
        .on("end", dragended);
    }
  }, [data]);

  // ─────────────────────────────────────────────────────────────
  //  Legend and Clusters
  // ─────────────────────────────────────────────────────────────
  
  const clusters = data ? Array.from(new Set(data.nodes.map(n => n.cluster_id).filter(id => id !== undefined)))
    .map(id => {
      const node = data.nodes.find(n => n.cluster_id === id);
      return { id, label: node?.thematic_label || `Cluster ${id}` };
    }) : [];

  return (
    <div className="relative w-full h-[500px] bg-slate-950 overflow-hidden rounded-xl border border-slate-800 shadow-2xl">
      <svg ref={svgRef} className="w-full h-full cursor-grab active:cursor-grabbing" />
      
      {/* Legend Overlay */}
      {clusters.length > 0 && (
        <div className="absolute top-4 right-4 p-4 bg-slate-900/80 backdrop-blur-md border border-white/10 rounded-lg shadow-xl max-w-xs z-10 transition-all hover:bg-slate-900">
          <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Thematic Clusters</h3>
          <div className="space-y-2 max-h-[250px] overflow-y-auto pr-2 custom-scrollbar">
            {clusters.map((cluster) => (
              <div key={cluster.id} className="flex items-center gap-3 group animate-in slide-in-from-right-4 duration-300">
                <div 
                  className="w-3 h-3 rounded-full shadow-sm shadow-blue-500/20" 
                  style={{ backgroundColor: CLUSTER_COLORS[cluster.id % CLUSTER_COLORS.length] }}
                />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm text-slate-200 truncate group-hover:text-blue-400 transition-colors">
                      {cluster.label}
                    </span>
                    <button
                      onClick={async (e) => {
                        e.stopPropagation();
                        try {
                          const res = await shareCluster(cluster.id);
                          const url = `${window.location.origin}${res.url}`;
                          await navigator.clipboard.writeText(url);
                          alert(`Share link copied to clipboard!\n${url}`);
                        } catch (err) {
                          alert("Failed to create share link");
                        }
                      }}
                      className="p-1 opacity-0 group-hover:opacity-100 text-slate-500 hover:text-blue-400 transition-all"
                      title="Share this cluster"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><polyline points="16 6 12 2 8 6"/><line x1="12" y1="2" x2="12" y2="15"/></svg>
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Loading Overlay */}
      {loading && (
        <div className="absolute inset-0 flex items-center justify-center bg-slate-950/50 backdrop-blur-sm z-20">
          <div className="flex flex-col items-center gap-3">
            <div className="w-10 h-10 border-4 border-blue-500/30 border-t-blue-500 rounded-full animate-spin" />
            <span className="text-sm text-blue-400 font-medium animate-pulse">Mapping Knowledge...</span>
          </div>
        </div>
      )}

      {selectedNode && (
        <div className="absolute top-4 right-4 w-64 bg-card/95 backdrop-blur border border-border p-4 rounded-xl shadow-xl animate-in fade-in slide-in-from-right-4 transition-all z-10">
          <button 
            onClick={() => setSelectedNode(null)}
            className="absolute top-2 right-2 text-muted-foreground hover:text-accent p-1"
          >
            ×
          </button>
          <div className="flex items-center gap-2 mb-2">
            <div className="w-2 h-2 rounded-full" style={{ background: TYPE_COLORS[selectedNode.type] || "#737373" }} />
            <span className="text-[10px] font-bold text-muted-foreground uppercase">{selectedNode.type}</span>
          </div>
          <h4 className="text-sm font-bold mb-1">{selectedNode.name}</h4>
          <p className="text-[10px] text-muted-foreground mb-4">Linked across {selectedNode.count} curated insights.</p>
          <div className="space-y-4">
            <div className="text-[9px] font-bold text-muted-foreground uppercase border-b border-border pb-1">Contextual Connections</div>
            <div className="flex flex-wrap gap-1">
              <span className="text-[9px] bg-muted px-2 py-1 rounded text-foreground font-mono">Linked Intelligence</span>
            </div>
            
            <button 
              onClick={() => onNodeClick?.(selectedNode.name)}
              className="w-full py-2 bg-accent text-white rounded-lg text-[10px] font-black uppercase tracking-widest hover:bg-accent/80 transition-colors shadow-lg shadow-accent/20"
            >
              Filter Feed
            </button>
          </div>
        </div>
      )}

      <div className="absolute bottom-4 left-4 flex gap-4 pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity">
        {Object.entries(TYPE_COLORS).map(([type, color]) => (
          <div key={type} className="flex items-center gap-1.5">
            <div className="w-2 h-2 rounded-full" style={{ background: color }} />
            <span className="text-[10px] font-bold text-muted-foreground uppercase">{type}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
