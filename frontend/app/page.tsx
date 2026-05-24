"use client";

import { useEffect, useState } from "react";
import {
  FileText,
  ListChecks,
  Code2,
  FolderOpen,
  RefreshCw,
  Upload,
} from "lucide-react";
import { StatCard } from "@/components/StatCard";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, DashboardStats, IngestResponse } from "@/services/api";

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [ingesting, setIngesting] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<IngestResponse | null>(null);

  const loadStats = async () => {
    try {
      const data = await api.getStats();
      setStats(data);
    } catch {
      setStats(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStats();
  }, []);

  const runIngest = async (source: "jira" | "codebeamer" | "github") => {
    setIngesting(source);
    try {
      const fn = {
        jira: api.ingestJira,
        codebeamer: api.ingestCodebeamer,
        github: api.ingestGitHub,
      }[source];
      const result = await fn();
      setLastResult(result);
      await loadStats();
    } catch (e) {
      setLastResult({
        success: false,
        documents_indexed: 0,
        duplicates_skipped: 0,
        message: e instanceof Error ? e.message : "Ingestion failed",
      });
    } finally {
      setIngesting(null);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setIngesting("upload");
    try {
      const result = await api.uploadFile(file, "gherkin_steps");
      setLastResult(result);
      await loadStats();
    } catch (err) {
      setLastResult({
        success: false,
        documents_indexed: 0,
        duplicates_skipped: 0,
        message: err instanceof Error ? err.message : "Upload failed",
      });
    } finally {
      setIngesting(null);
    }
  };

  return (
    <div className="p-8 space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Dashboard</h1>
          <p className="text-muted-foreground mt-1">
            Test automation intelligence overview
          </p>
        </div>
        <Button variant="outline" onClick={loadStats} disabled={loading}>
          <RefreshCw className={`h-4 w-4 mr-2 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatCard title="Requirements" value={stats?.requirements_count ?? "—"} icon={FileText} />
        <StatCard title="Gherkin Steps" value={stats?.gherkin_steps_count ?? "—"} icon={ListChecks} />
        <StatCard title="Cypress Impl." value={stats?.cypress_steps_count ?? stats?.cypress_implementations_count ?? "—"} icon={Code2} />
        <StatCard title="Feature Files" value={stats?.feature_files_count ?? "—"} icon={FolderOpen} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Ingestion</CardTitle>
            <CardDescription>
              Connect data sources and index into the vector database
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <Button
                onClick={() => runIngest("jira")}
                disabled={!!ingesting}
                variant="outline"
              >
                {ingesting === "jira" ? "Syncing..." : "Sync Jira"}
              </Button>
              <Button
                onClick={() => runIngest("codebeamer")}
                disabled={!!ingesting}
                variant="outline"
              >
                {ingesting === "codebeamer" ? "Syncing..." : "Sync Codebeamer"}
              </Button>
              <Button
                onClick={() => runIngest("github")}
                disabled={!!ingesting}
                variant="outline"
              >
                {ingesting === "github" ? "Syncing..." : "Sync GitHub"}
              </Button>
              <Button variant="outline" asChild disabled={!!ingesting}>
                <label className="cursor-pointer flex items-center justify-center gap-2">
                  <Upload className="h-4 w-4" />
                  Upload .feature
                  <input
                    type="file"
                    accept=".feature,.js,.ts"
                    className="hidden"
                    onChange={handleFileUpload}
                  />
                </label>
              </Button>
            </div>
            {lastResult && (
              <p className={`text-sm ${lastResult.success ? "text-green-400" : "text-red-400"}`}>
                {lastResult.message}
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Index Summary</CardTitle>
            <CardDescription>Total documents in vector database</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="text-4xl font-bold text-primary">
              {stats?.total_indexed ?? 0}
            </div>
            <p className="text-sm text-muted-foreground mt-2">
              Last ingestion:{" "}
              {stats?.last_ingestion
                ? new Date(stats.last_ingestion).toLocaleString()
                : "Never"}
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
