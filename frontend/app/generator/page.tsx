"use client";

import { useState } from "react";
import { ChatPanel } from "@/components/ChatPanel";
import { CodeEditor } from "@/components/CodeEditor";
import { ReusableStepPanel } from "@/components/ReusableStepPanel";
import { TraceabilityView } from "@/components/TraceabilityView";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  api,
  GenerateCypressResponse,
  GenerateGherkinResponse,
  ReuseSuggestResponse,
} from "@/services/api";

export default function GeneratorPage() {
  const [loading, setLoading] = useState(false);
  const [reusePreview, setReusePreview] = useState<ReuseSuggestResponse | null>(null);
  const [gherkinResult, setGherkinResult] = useState<GenerateGherkinResponse | null>(null);
  const [cypressResult, setCypressResult] = useState<GenerateCypressResponse | null>(null);

  const handleGenerate = async (requirement: string) => {
    setLoading(true);
    setCypressResult(null);
    setGherkinResult(null);
    try {
      const reuse = await api.suggestReuse(requirement);
      setReusePreview(reuse);

      const gherkin = await api.generateGherkin(requirement);
      setGherkinResult(gherkin);

      if (gherkin.missing_steps.length > 0) {
        const cypress = await api.generateCypress(
          gherkin.missing_steps,
          requirement
        );
        setCypressResult(cypress);
      }
    } finally {
      setLoading(false);
    }
  };

  const displayReuse = gherkinResult?.reusable_steps?.length
    ? gherkinResult.reusable_steps
    : reusePreview?.reusable_steps ?? [];

  return (
    <div className="p-8 space-y-6 h-full">
      <div>
        <h1 className="text-3xl font-bold">AI Test Generator</h1>
        <p className="text-muted-foreground mt-1">
          Reuse existing Gherkin steps first — generate only what is missing
        </p>
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-1 space-y-4">
          <ChatPanel
            onSubmit={handleGenerate}
            loading={loading}
            placeholder="Paste a Jira story, Codebeamer requirement, or acceptance criteria..."
          />

          <ReusableStepPanel
            steps={displayReuse}
            reuseRatio={reusePreview?.reuse_ratio}
          />

          {gherkinResult && gherkinResult.missing_steps.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Missing Steps (to generate)</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {gherkinResult.missing_steps.map((step, i) => (
                  <code key={i} className="block text-sm text-amber-400">
                    {step}
                  </code>
                ))}
              </CardContent>
            </Card>
          )}

          {gherkinResult?.missing_steps.length === 0 && gherkinResult.reusable_steps.length > 0 && (
            <p className="text-sm text-green-400">
              All steps covered by existing automation — no new Cypress code required.
            </p>
          )}
        </div>

        <div className="xl:col-span-2 space-y-4">
          {gherkinResult?.traceability && (
            <TraceabilityView graph={gherkinResult.traceability} />
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            <CodeEditor
              title="Generated Feature File"
              code={gherkinResult?.generated_feature || ""}
              language="gherkin"
            />
            <div className="space-y-2">
              <CodeEditor
                title={
                  gherkinResult?.missing_steps.length
                    ? "Cypress (missing steps only)"
                    : "Cypress Implementations"
                }
                code={cypressResult?.full_code || ""}
                language="javascript"
              />
              {gherkinResult && (
                <div className="flex gap-2 flex-wrap">
                  <Badge variant="outline">
                    {gherkinResult.reusable_steps.length} reused
                  </Badge>
                  <Badge variant="outline">
                    {gherkinResult.missing_steps.length} missing
                  </Badge>
                  <Badge variant="secondary">
                    {gherkinResult.context_used} kb matches
                  </Badge>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
