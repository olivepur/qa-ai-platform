"use client";

import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CodeEditor } from "@/components/CodeEditor";
import { api, GherkinStepItem, RAGResult } from "@/services/api";

export default function KnowledgeBasePage() {
  const [steps, setSteps] = useState<GherkinStepItem[]>([]);
  const [searchResults, setSearchResults] = useState<RAGResult[]>([]);
  const [query, setQuery] = useState("");
  const [collection, setCollection] = useState("gherkin_steps");
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.listGherkinSteps().then(setSteps).catch(() => setSteps([]));
  }, []);

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const res = await api.queryRAG(query, collection);
      setSearchResults(res.results);
    } catch {
      setSearchResults([]);
    } finally {
      setLoading(false);
    }
  };

  const items = query.trim() && searchResults.length > 0
    ? searchResults.map((r) => ({
        id: r.id,
        step_text: r.content,
        step_type: r.metadata.step_type as string,
        file_path: r.metadata.file_path as string,
        tags: r.tags,
        score: r.score,
      }))
    : steps.map((s) => ({ ...s, score: undefined }));

  return (
    <div className="p-8 space-y-6">
      <div>
        <h1 className="text-3xl font-bold">Knowledge Base</h1>
        <p className="text-muted-foreground mt-1">
          Browse indexed Gherkin steps and Cypress implementations
        </p>
      </div>

      <div className="flex gap-4 flex-wrap items-center">
        <div className="relative flex-1 min-w-[300px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            className="pl-10"
            placeholder="Vector search knowledge base..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
          />
        </div>
        <select
          value={collection}
          onChange={(e) => setCollection(e.target.value)}
          className="h-10 rounded-md border border-input bg-background px-3 text-sm"
        >
          <option value="gherkin_steps">Gherkin Steps</option>
          <option value="cypress_implementations">Cypress Implementations</option>
          <option value="feature_files">Feature Files</option>
        </select>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-3 max-h-[600px] overflow-y-auto">
          {items.length === 0 && (
            <p className="text-muted-foreground text-center py-12">
              No steps indexed. Upload feature files or sync GitHub from Dashboard.
            </p>
          )}
          {items.map((step) => (
            <Card
              key={step.id}
              className="cursor-pointer hover:border-primary/50 transition-colors"
              onClick={() => setSelectedCode(step.step_text)}
            >
              <CardHeader className="py-3">
                <div className="flex items-start justify-between gap-2">
                  <code className="text-sm text-green-400 flex-1">{step.step_text}</code>
                  {"score" in step && step.score !== undefined && (
                    <Badge>{(step.score * 100).toFixed(0)}%</Badge>
                  )}
                </div>
              </CardHeader>
              <CardContent className="pt-0 pb-3">
                <div className="flex gap-2 flex-wrap">
                  {step.step_type && <Badge variant="outline">{step.step_type}</Badge>}
                  {step.file_path && (
                    <span className="text-xs text-muted-foreground font-mono">
                      {step.file_path}
                    </span>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
          {loading && <p className="text-center text-muted-foreground">Searching...</p>}
        </div>

        <div>
          {selectedCode ? (
            <CodeEditor title="Step Detail" code={selectedCode} language="gherkin" />
          ) : (
            <Card className="h-full min-h-[300px] flex items-center justify-center">
              <CardContent>
                <p className="text-muted-foreground text-center">
                  Select a step to view details
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
