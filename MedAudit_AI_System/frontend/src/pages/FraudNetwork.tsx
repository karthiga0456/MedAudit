import { useEffect, useState, useRef } from "react";
import { motion } from "framer-motion";
import * as d3 from "d3";
import { adminApi } from "@/services/api";
import { Card, StatCard, Badge, Spinner } from "@/components/ui";
import { formatINR } from "@/lib/utils";
import { Network, AlertTriangle } from "lucide-react";

interface NetworkNode extends d3.SimulationNodeDatum {
  id: string; name: string; city?: string; state?: string;
  fraud_risk_score: number; fraud_incident_count: number; tier?: string;
}
interface NetworkEdge {
  source: string | NetworkNode; target: string | NetworkNode;
  type: string; weight: number;
}

function D3FraudGraph({ nodes, edges }: { nodes: NetworkNode[]; edges: NetworkEdge[] }) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current || nodes.length === 0) return;
    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    const W = svgRef.current.clientWidth || 800;
    const H = svgRef.current.clientHeight || 500;

    const g = svg.append("g");

    // Zoom
    svg.call(d3.zoom<SVGSVGElement, unknown>().on("zoom", (e) => g.attr("transform", e.transform)) as any);

    // Color scale
    const colorScale = d3.scaleLinear<string>()
      .domain([0, 0.5, 1]).range(["#00D68F", "#FFB800", "#FF3D57"]);

    // Simulation
    const sim = d3.forceSimulation<NetworkNode>(nodes)
      .force("link", d3.forceLink<NetworkNode, NetworkEdge>(edges).id((d) => d.id).distance(120).strength(0.5))
      .force("charge", d3.forceManyBody().strength(-300))
      .force("center", d3.forceCenter(W / 2, H / 2))
      .force("collision", d3.forceCollide().radius(40));

    // Edges
    const link = g.append("g").selectAll("line").data(edges).enter().append("line")
      .attr("stroke", "#2A3D52").attr("stroke-opacity", 0.6).attr("stroke-width", (d) => (d.weight ?? 0.5) * 2);

    // Glow filter
    const defs = svg.append("defs");
    const filter = defs.append("filter").attr("id", "glow");
    filter.append("feGaussianBlur").attr("stdDeviation", "4").attr("result", "coloredBlur");
    const merge = filter.append("feMerge");
    merge.append("feMergeNode").attr("in", "coloredBlur");
    merge.append("feMergeNode").attr("in", "SourceGraphic");

    // Nodes
    const node = g.append("g").selectAll("g").data(nodes).enter().append("g")
      .call(d3.drag<SVGGElement, NetworkNode>()
        .on("start", (e, d) => { if (!e.active) sim.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
        .on("drag", (e, d) => { d.fx = e.x; d.fy = e.y; })
        .on("end", (e, d) => { if (!e.active) sim.alphaTarget(0); d.fx = null; d.fy = null; })
      );

    node.append("circle")
      .attr("r", (d) => 12 + d.fraud_risk_score * 20)
      .attr("fill", (d) => colorScale(d.fraud_risk_score))
      .attr("fill-opacity", 0.8)
      .attr("stroke", (d) => colorScale(d.fraud_risk_score))
      .attr("stroke-width", 2)
      .attr("filter", "url(#glow)")
      .style("cursor", "pointer");

    node.append("text")
      .text((d) => d.name.split(" ")[0])
      .attr("text-anchor", "middle").attr("dy", (d) => 18 + d.fraud_risk_score * 20)
      .attr("fill", "#8899AA").attr("font-size", "10px").attr("font-family", "JetBrains Mono");

    // Tooltip
    const tooltip = d3.select("body").append("div")
      .style("position", "fixed").style("background", "#0D1117").style("border", "1px solid #1E2A3A")
      .style("border-radius", "8px").style("padding", "12px").style("font-size", "12px")
      .style("color", "#E8EDF5").style("pointer-events", "none").style("opacity", 0).style("z-index", "9999");

    node.on("mouseover", (event, d) => {
      tooltip.transition().duration(200).style("opacity", 1);
      tooltip.html(`<strong style="color:#00E5FF">${d.name}</strong><br/>
        City: ${d.city ?? "—"}<br/>Risk: <span style="color:#FF3D57">${(d.fraud_risk_score * 100).toFixed(0)}%</span><br/>
        Incidents: ${d.fraud_incident_count}`);
    })
    .on("mousemove", (event) => {
      tooltip.style("left", event.clientX + 12 + "px").style("top", event.clientY - 28 + "px");
    })
    .on("mouseout", () => tooltip.transition().duration(200).style("opacity", 0));

    sim.on("tick", () => {
      link.attr("x1", (d: any) => d.source.x).attr("y1", (d: any) => d.source.y)
          .attr("x2", (d: any) => d.target.x).attr("y2", (d: any) => d.target.y);
      node.attr("transform", (d) => `translate(${d.x},${d.y})`);
    });

    return () => { tooltip.remove(); sim.stop(); };
  }, [nodes, edges]);

  return <svg ref={svgRef} className="w-full h-full" />;
}

export default function FraudNetwork() {
  const [data, setData] = useState<{ nodes: NetworkNode[]; edges: NetworkEdge[] }>({ nodes: [], edges: [] });
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<NetworkNode | null>(null);

  useEffect(() => {
    adminApi.fraudNetwork().then(r => setData(r.data)).catch(() => {
      // Mock data for demo
      setData({
        nodes: [
          { id: "1", name: "Apollo Hospital", city: "Delhi", fraud_risk_score: 0.8, fraud_incident_count: 12, tier: "tier1" },
          { id: "2", name: "Fortis Healthcare", city: "Mumbai", fraud_risk_score: 0.4, fraud_incident_count: 5, tier: "tier1" },
          { id: "3", name: "Medanta", city: "Gurugram", fraud_risk_score: 0.9, fraud_incident_count: 18, tier: "tier1" },
          { id: "4", name: "City Clinic", city: "Delhi", fraud_risk_score: 0.6, fraud_incident_count: 7, tier: "tier2" },
          { id: "5", name: "Max Hospital", city: "Mumbai", fraud_risk_score: 0.3, fraud_incident_count: 2, tier: "tier1" },
          { id: "6", name: "Kokilaben", city: "Mumbai", fraud_risk_score: 0.5, fraud_incident_count: 6, tier: "tier1" },
          { id: "7", name: "Narayana Health", city: "Bangalore", fraud_risk_score: 0.2, fraud_incident_count: 1, tier: "tier2" },
          { id: "8", name: "District Hospital", city: "Delhi", fraud_risk_score: 0.85, fraud_incident_count: 15, tier: "tier3" },
        ],
        edges: [
          { source: "1", target: "3", type: "shared_city_risk", weight: 0.85 },
          { source: "1", target: "4", type: "shared_city_risk", weight: 0.7 },
          { source: "3", target: "8", type: "shared_city_risk", weight: 0.87 },
          { source: "2", target: "5", type: "shared_city_risk", weight: 0.35 },
          { source: "2", target: "6", type: "shared_city_risk", weight: 0.45 },
          { source: "4", target: "8", type: "shared_city_risk", weight: 0.72 },
        ],
      });
    }).finally(() => setLoading(false));
  }, []);

  const highRisk = data.nodes.filter(n => n.fraud_risk_score > 0.7);
  const avgRisk = data.nodes.reduce((s, n) => s + n.fraud_risk_score, 0) / (data.nodes.length || 1);

  return (
    <div className="p-8 space-y-6 h-full flex flex-col">
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="flex items-start justify-between flex-shrink-0">
        <div>
          <h1 className="font-display font-bold text-2xl text-text-primary flex items-center gap-3">
            <Network className="text-accent-red" size={24} /> Hospital Fraud Network
          </h1>
          <p className="text-text-muted text-sm mt-1">Graph clustering of suspicious billing patterns across hospital networks</p>
        </div>
        <div className="flex items-center gap-3 text-xs font-mono">
          {[{ label: "Low", color: "#00D68F" }, { label: "Medium", color: "#FFB800" }, { label: "High", color: "#FF3D57" }].map(({ label, color }) => (
            <div key={label} className="flex items-center gap-1.5">
              <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: color, boxShadow: `0 0 6px ${color}` }} />
              <span className="text-text-muted">{label}</span>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-4 flex-shrink-0">
        <StatCard label="Hospitals Mapped" value={String(data.nodes.length)} icon={<Network size={20} />} accent="cyan" />
        <StatCard label="High Risk" value={String(highRisk.length)} icon={<AlertTriangle size={20} />} accent="red" />
        <StatCard label="Avg Risk Score" value={`${(avgRisk * 100).toFixed(0)}%`} accent="gold" />
        <StatCard label="Risk Connections" value={String(data.edges.length)} accent="purple" />
      </div>

      {/* Graph */}
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2 }} className="flex-1 min-h-0">
        <Card className="h-full p-0 overflow-hidden relative">
          {loading ? (
            <div className="flex items-center justify-center h-full"><Spinner size="lg" /></div>
          ) : (
            <>
              <D3FraudGraph nodes={data.nodes} edges={data.edges} />
              {/* Overlay legend */}
              <div className="absolute top-4 left-4 bg-bg-surface/90 border border-border rounded-xl p-4 text-xs space-y-2">
                <p className="text-text-muted font-mono uppercase tracking-widest text-[10px] mb-2">Node Size = Risk Score</p>
                <p className="text-text-muted">🖱 Drag nodes to rearrange</p>
                <p className="text-text-muted">🔍 Scroll to zoom</p>
                <p className="text-text-muted">Hover for details</p>
              </div>
            </>
          )}
        </Card>
      </motion.div>

      {/* High risk table */}
      <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 }} className="flex-shrink-0">
        <Card>
          <div className="px-6 py-4 border-b border-border">
            <h3 className="font-display font-semibold text-text-primary">High Risk Hospitals</h3>
          </div>
          <div className="divide-y divide-border">
            {highRisk.slice(0, 4).map((h) => (
              <div key={h.id} className="flex items-center justify-between px-6 py-3">
                <div className="flex items-center gap-3">
                  <div className="w-2 h-2 rounded-full bg-accent-red" style={{ boxShadow: "0 0 6px #FF3D57" }} />
                  <span className="text-text-primary text-sm">{h.name}</span>
                  <span className="text-text-muted text-xs">{h.city}</span>
                </div>
                <div className="flex items-center gap-4">
                  <span className="text-accent-red font-mono text-sm">{(h.fraud_risk_score * 100).toFixed(0)}% risk</span>
                  <Badge variant="red">{h.fraud_incident_count} incidents</Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </motion.div>
    </div>
  );
}
