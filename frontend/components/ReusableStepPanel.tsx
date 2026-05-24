"use client";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { FileCode, GitBranch, Layers } from "lucide-react";

export interface ReusableStepData {
  step_text: string;
  score: number;
  source: string;
  feature?: string | null;
  scenario?: string | null;
  file_path?: string | null;
  tags?: string[];
  cypress_implementation?: string | null;
  cypress_source?: string | null;
}

interface ReusableStepPanelProps {
  steps: ReusableStepData[];
  reuseRatio?: number;
}

export function ReusableStepPanel({ steps, reuseRatio }: ReusableStepPanelProps) {
  if (steps.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Layers className="h-4 w-4 text-primary" />
            Reusable Step Suggestions
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            No matching steps in the knowledge base. Index your automation repo from the Dashboard first.
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="text-base flex items-center gap-2">
            <Layers className="h-4 w-4 text-primary" />
            Reusable Step Suggestions
          </CardTitle>
          {reuseRatio !== undefined && (
            <Badge variant="secondary">
              {(reuseRatio * 100).toFixed(0)}% coverage estimate
            </Badge>
          )}
        </div>
        <p className="text-xs text-muted-foreground">
          Existing steps ranked by semantic similarity — reuse these before generating new ones
        </p>
      </CardHeader>
      <CardContent className="space-y-4 max-h-[480px] overflow-y-auto">
        {steps.map((step, i) => (
          <div
            key={i}
            className="rounded-lg border border-border p-3 space-y-2 bg-muted/20"
          >
            <div className="flex items-start gap-2">
              <Badge className="shrink-0">{(step.score * 100).toFixed(0)}%</Badge>
              <code className="text-sm text-green-400 flex-1">{step.step_text}</code>
            </div>
            <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
              {step.feature && (
                <span className="flex items-center gap-1">
                  <GitBranch className="h-3 w-3" />
                  {step.feature}
                  {step.scenario && ` / ${step.scenario}`}
                </span>
              )}
              {step.file_path && (
                <span className="flex items-center gap-1 font-mono">
                  <FileCode className="h-3 w-3" />
                  {step.file_path}
                </span>
              )}
            </div>
            {step.tags && step.tags.length > 0 && (
              <div className="flex gap-1 flex-wrap">
                {step.tags.slice(0, 5).map((t) => (
                  <Badge key={t} variant="outline" className="text-xs">
                    @{t}
                  </Badge>
                ))}
              </div>
            )}
            {step.cypress_implementation && (
              <pre className="text-xs bg-background/80 rounded p-2 overflow-x-auto text-amber-200/90 border border-border">
                {step.cypress_source && (
                  <span className="text-muted-foreground block mb-1">
                    {step.cypress_source}
                  </span>
                )}
                {step.cypress_implementation.slice(0, 400)}
                {step.cypress_implementation.length > 400 ? "…" : ""}
              </pre>
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
