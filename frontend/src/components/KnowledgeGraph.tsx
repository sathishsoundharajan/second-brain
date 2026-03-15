
"use client";

import { useEffect, useRef, useState, useMemo } from "react";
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
  concept: "#6366f1",
  person: "#ec4899",
  article: "#ffffff",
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

  // ─────────────────────────────────────────────────────────────
  //  Legend and Clusters
  // ─────────────────────────────────────────────────────────────
  
  const clusters = useMemo(() => {
    if (!data) return [];
    return Array.from(new Set(data.nodes.map(n => n.cluster_id).filter(id => id !== undefined && id !== null)))
      .map(id => {
        const node = data.nodes.find(n => n.cluster_id === id);
        return { id: id as number, label: node?.thematic_label || `Cluster ${id}` };
      })
      .filter(c => c.label && c.label.toLowerCase() !== "null" && !c.label.startsWith("Cluster"))
      .sort((a, b) => a.label.localeCompare(b.label));
  }, [data]);

  useEffect(() => {
    if (!svgRef.current || !data) return;

    const width = svgRef.current.clientWidth;
    const height = svgRef.current.clientHeight || 500;

    const svg = d3.select(svgRef.current)
      .attr("viewBox", [0, 0, width, height]);

    svg.selectAll("*").remove();

    const simulation = d3.forceSimulation<GraphNode>(data.nodes)
      .force("link", d3.forceLink<GraphNode, GraphLink>(data.links).id((d) => d.id).distance((d) => d.type === 'article_entity_link' ? 50 : 100))
      .force("charge", d3.forceManyBody().strength(-300))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force("collision", d3.forceCollide<GraphNode>().radius((d) => Math.sqrt(d.count) * 4 + 15));

    const g = svg.append("g");

    const link = g.append("g")
      .selectAll("line")
      .data(data.links)
      .join("line")
      .attr("stroke", "#94a3b8")
      .attr("stroke-opacity", (d) => d.type === 'article_entity_link' ? 0.2 : 0.4)
      .attr("stroke-width", (d) => Math.sqrt(d.weight) + 0.5)
      .attr("stroke-dasharray", (d) => d.type === 'article_entity_link' ? "4 4" : "none");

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
      .attr("stroke", "white")
      .attr("stroke-width", 2)
      .attr("class", (d) => d.type === 'article' ? "animate-pulse" : "");

    node.append("text")
      .attr("dy", (d) => (d.type === 'article' ? 14 : Math.sqrt(d.count) * 4 + 16))
      .attr("text-anchor", "middle")
      .attr("font-size", (d) => d.type === 'article' ? "9px" : "11px")
      .attr("font-weight", (d) => d.type === 'article' ? "500" : "800")
      .attr("class", "fill-slate-600 dark:fill-slate-300 font-mono")
      .text((d) => d.name.length > 20 ? d.name.substring(0, 17) + "..." : d.name);

    // Cluster labels layer (spatial labels)
    const clusterLabels = g.append("g")
      .selectAll("text")
      .data(clusters.filter(c => c.label !== "null"))
      .join("text")
      .attr("font-size", "48px")
      .attr("font-weight", "900")
      .attr("fill", "var(--foreground)")
      .attr("fill-opacity", 0.08)
      .attr("text-anchor", "middle")
      .attr("pointer-events", "none")
      .text(d => d.label.toUpperCase());

    simulation.on("tick", () => {
      link
        .attr("x1", (d) => (d.source as GraphNode).x ?? 0)
        .attr("y1", (d) => (d.source as GraphNode).y ?? 0)
        .attr("x2", (d) => (d.target as GraphNode).x ?? 0)
        .attr("y2", (d) => (d.target as GraphNode).y ?? 0);

      node.attr("transform", (d) => `translate(${d.x},${d.y})`);

      // Update cluster label positions
      clusterLabels.attr("transform", d => {
        const clusterNodes = data.nodes.filter(n => n.cluster_id === d.id);
        if (clusterNodes.length === 0) return "translate(0,0)";
        const avgX = d3.mean(clusterNodes, n => n.x ?? 0) ?? 0;
        const avgY = d3.mean(clusterNodes, n => n.y ?? 0) ?? 0;
        return `translate(${avgX},${avgY})`;
      });
    });

    const zoom = d3.zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.1, 10]) // Increased zoom range
      .on("zoom", (event) => g.attr("transform", event.transform));

    svg.call(zoom);

    function drag(simulation: d3.Simulation<GraphNode, undefined>) {
      function dragstarted(event: d3.D3DragEvent<SVGGElement, GraphNode, GraphNode>) {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        event.subject.fx = event.subject.x;
        event.subject.fy = event.subject.y;
      }

      function dragged(event: d3.D3DragEvent<SVGGElement, GraphNode, GraphNode>) {
        event.subject.fx = event.x;
        event.subject.fy = event.y;
      }

      function dragended(event: d3.D3DragEvent<SVGGElement, GraphNode, GraphNode>) {
        if (!event.active) simulation.alphaTarget(0);
        event.subject.fx = null;
        event.subject.fy = null;
      }

      return d3.drag<SVGGElement, GraphNode>()
        .on("start", dragstarted)
        .on("drag", dragged)
        .on("end", dragended);
    }
  }, [data]);

  // Moved clusters useMemo to top

  return (
    <div className="relative w-full h-[600px] bg-[var(--background)] overflow-hidden rounded-[2.5rem] border border-[var(--border)] shadow-2xl transition-colors duration-500">
      <svg ref={svgRef} className="w-full h-full cursor-grab active:cursor-grabbing" />
      
      {/* Legend Overlay */}
      {clusters.length > 0 && (
        <div className="absolute top-8 right-8 p-6 bg-[var(--card)]/95 backdrop-blur-2xl border border-[var(--border)] rounded-[2.5rem] shadow-2xl max-w-xs z-10 transition-all">
          <h3 className="text-[11px] font-black text-slate-500 dark:text-slate-400 uppercase tracking-[0.4em] mb-6">Neural Clusters</h3>
          <div className="space-y-3 max-h-[300px] overflow-y-auto pr-2 custom-scrollbar">
            {clusters.map((cluster) => (
              <div key={cluster.id} className="flex items-center gap-3 group animate-in slide-in-from-right-4 duration-300">
                <div 
                  className="w-3 h-3 rounded-full shadow-sm shadow-blue-500/20" 
                  style={{ backgroundColor: CLUSTER_COLORS[cluster.id % CLUSTER_COLORS.length] }}
                />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-bold text-[var(--foreground)] truncate group-hover:text-accent transition-colors">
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
