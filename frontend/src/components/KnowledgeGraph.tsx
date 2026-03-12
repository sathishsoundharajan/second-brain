
"use client";

import { useEffect, useRef, useState } from "react";
import * as d3 from "d3";
import { fetchGraphData } from "@/lib/api";

interface GraphNode extends d3.SimulationNodeDatum {
  id: string;
  name: string;
  type: string;
  count: number;
  x?: number;
  y?: number;
  fx?: number | null;
  fy?: number | null;
}

interface GraphLink extends d3.SimulationLinkDatum<GraphNode> {
  source: string | GraphNode;
  target: string | GraphNode;
  weight: number;
}

interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

const TYPE_COLORS: Record<string, string> = {
  tool: "#FF5C39", // Coral
  concept: "#171717", // Black/Gray
  person: "#000000",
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
        const graphData = await fetchGraphData({ tag, platform });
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
    const height = 500;

    const svg = d3.select(svgRef.current)
      .attr("viewBox", [0, 0, width, height]);

    svg.selectAll("*").remove();

    const simulation = d3.forceSimulation<GraphNode>(data.nodes)
      .force("link", d3.forceLink<GraphNode, GraphLink>(data.links).id((d) => d.id).distance(100))
      .force("charge", d3.forceManyBody().strength(-200))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force("collision", d3.forceCollide<GraphNode>().radius((d) => Math.sqrt(d.count) * 4 + 10));

    const g = svg.append("g");

    const link = g.append("g")
      .attr("stroke", "#E5E5E5")
      .attr("stroke-opacity", 0.6)
      .selectAll("line")
      .data(data.links)
      .join("line")
      .attr("stroke-width", (d) => Math.sqrt(d.weight) + 0.5);

    const node = g.append("g")
      .selectAll("g")
      .data(data.nodes)
      .join("g")
      .attr("class", "cursor-pointer")
      .call(drag(simulation) as any)
      .on("click", (event, d) => setSelectedNode(d));

    node.append("circle")
      .attr("r", (d) => Math.sqrt(d.count) * 4 + 4)
      .attr("fill", (d) => TYPE_COLORS[d.type] || "#737373")
      .attr("stroke", "#fff")
      .attr("stroke-width", 2);

    node.append("text")
      .attr("dy", (d) => Math.sqrt(d.count) * 4 + 16)
      .attr("text-anchor", "middle")
      .attr("font-size", "10px")
      .attr("font-weight", "600")
      .attr("fill", "currentColor")
      .text((d) => d.name);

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

  if (loading) return <div className="w-full h-[500px] flex items-center justify-center text-muted-foreground animate-pulse bg-card border border-border rounded-2xl">Visualizing knowledge graph...</div>;

  return (
    <div className="relative border border-border rounded-2xl bg-card overflow-hidden group">
      <svg ref={svgRef} className="w-full h-[500px]" />
      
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
