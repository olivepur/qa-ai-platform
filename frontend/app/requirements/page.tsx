"use client";

import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, RequirementItem, RAGResult } from "@/services/api";

export default function RequirementsPage() {
  const [requirements, setRequirements] = useState<RequirementItem[]>([]);
  const [searchResults, setSearchResults] = useState<RAGResult[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [sourceFilter, setSourceFilter] = useState<string | undefined>();

  useEffect(() => {
    api.listRequirements(sourceFilter).then(setRequirements).catch(() => setRequirements([]));
  }, [sourceFilter]);

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const res = await api.queryRAG(query, "requirements");
      setSearchResults(res.results);
    } catch {
      setSearchResults([]);
    } finally {
      setLoading(false);
    }
  };

  type DisplayItem = RequirementItem & { score?: number };

  const displayItems: DisplayItem[] =
    query.trim() && searchResults.length > 0
      ? searchResults.map((r) => ({
          id: r.id,
          external_id: (r.metadata.external_id as string) || r.id,
          title: (r.metadata.title as string) || r.content.slice(0, 80),
          description: r.content,
          source: r.source,
          status: (r.metadata.status as string) || null,
          acceptance_criteria: null,
          metadata: r.metadata,
          score: r.score,
        }))
      : requirements;

  return (
    <div className="p-8 space-y-6">
      <div>
        <h1 className="text-3xl font-bold">Requirements Explorer</h1>
        <p className="text-muted-foreground mt-1">
          Browse and semantically search Jira & Codebeamer requirements
        </p>
      </div>

      <div className="flex gap-4 flex-wrap">
        <div className="relative flex-1 min-w-[300px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            className="pl-10"
            placeholder="Semantic search requirements..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
          />
        </div>
        <div className="flex gap-2">
          {["all", "jira", "codebeamer"].map((s) => (
            <button
              key={s}
              onClick={() => setSourceFilter(s === "all" ? undefined : s)}
              className={`px-3 py-1.5 rounded-md text-sm ${
                (s === "all" && !sourceFilter) || sourceFilter === s
                  ? "bg-primary text-primary-foreground"
                  : "bg-secondary text-secondary-foreground"
              }`}
            >
              {s.charAt(0).toUpperCase() + s.slice(1)}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-4">
        {displayItems.length === 0 && (
          <p className="text-muted-foreground text-center py-12">
            No requirements found. Run ingestion from the Dashboard.
          </p>
        )}
        {displayItems.map((req) => (
          <Card key={req.id}>
            <CardHeader className="pb-2">
              <div className="flex items-start justify-between gap-4">
                <CardTitle className="text-lg">{req.title}</CardTitle>
                <div className="flex gap-2 shrink-0">
                  <Badge variant="outline">{req.source}</Badge>
                  {req.score !== undefined && (
                    <Badge>{(req.score * 100).toFixed(0)}% match</Badge>
                  )}
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground font-mono mb-2">{req.external_id}</p>
              {req.description && (
                <p className="text-sm line-clamp-3">{req.description}</p>
              )}
              {req.status && (
                <Badge variant="secondary" className="mt-2">{req.status}</Badge>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
      {loading && <p className="text-center text-muted-foreground">Searching...</p>}
    </div>
  );
}
