"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ArrowRight, FileText, Code2, ListChecks, Target } from "lucide-react";

export interface TraceabilityNode {
  id: string;
  label: string;
  type: string;
  metadata?: Record<string, unknown>;
}

export interface TraceabilityEdge {
  source: string;
  target: string;
  relation: string;
}

export interface TraceabilityGraph {
  requirement_id?: string | null;
  nodes: TraceabilityNode[];
  edges: TraceabilityEdge[];
}

const TYPE_ICONS: Record<string, typeof Target> = {
  requirement: Target,
  feature_file: FileText,
  gherkin_step: ListChecks,
  cypress_implementation: Code2,
};

const TYPE_COLORS: Record<string, string> = {
  requirement: "border-primary/50 bg-primary/10",
  feature_file: "border-blue-500/50 bg-blue-500/10",
  gherkin_step: "border-green-500/50 bg-green-500/10",
  cypress_implementation: "border-amber-500/50 bg-amber-500/10",
};

interface TraceabilityViewProps {
  graph: TraceabilityGraph | null;
}

export function TraceabilityView({ graph }: TraceabilityViewProps) {
  if (!graph || graph.nodes.length === 0) {
    return null;
  }

  const nodeMap = Object.fromEntries(graph.nodes.map((n) => [n.id, n]));
  const reqNodes = graph.nodes.filter((n) => n.type === "requirement");
  const chains: TraceabilityNode[][] = [];

  for (const req of reqNodes) {
    const chain = [req];
    let current = req.id;
    const visited = new Set([current]);
    for (let depth = 0; depth < 4; depth++) {
      const edge = graph.edges.find(
        (e) => e.source === current && !visited.has(e.target)
      );
      if (!edge) break;
      const next = nodeMap[edge.target];
      if (!next) break;
      chain.push(next);
      visited.add(next.id);
      current = next.id;
    }
    if (chain.length > 1) chains.push(chain);
  }

  if (chains.length === 0) {
    chains.push(graph.nodes.slice(0, 6));
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Traceability</CardTitle>
        <p className="text-xs text-muted-foreground">
          Requirement → Feature File → Gherkin Steps → Cypress Implementation
        </p>
      </CardHeader>
      <CardContent className="space-y-4">
        {chains.map((chain, ci) => (
          <div key={ci} className="flex flex-wrap items-center gap-2">
            {chain.map((node, ni) => {
              const Icon = TYPE_ICONS[node.type] || Target;
              return (
                <div key={node.id} className="flex items-center gap-2">
                  {ni > 0 && (
                    <ArrowRight className="h-4 w-4 text-muted-foreground shrink-0" />
                  )}
                  <div
                    className={`rounded-lg border px-3 py-2 max-w-[220px] ${
                      TYPE_COLORS[node.type] || "border-border"
                    }`}
                  >
                    <div className="flex items-center gap-1.5 mb-1">
                      <Icon className="h-3.5 w-3.5 shrink-0" />
                      <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
                        {node.type.replace("_", " ")}
                      </span>
                    </div>
                    <p className="text-xs font-medium line-clamp-2">{node.label}</p>
                  </div>
                </div>
              );
            })}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
