const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchApi<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }
  return res.json();
}

export interface DashboardStats {
  requirements_count: number;
  gherkin_steps_count: number;
  cypress_implementations_count?: number;
  cypress_steps_count: number;
  feature_files_count: number;
  total_indexed: number;
  last_ingestion: string | null;
}

export interface ReusableStep {
  step_text: string;
  score: number;
  source: string;
  feature?: string | null;
  scenario?: string | null;
  file_path?: string | null;
  tags?: string[];
  cypress_implementation?: string | null;
  cypress_source?: string | null;
  metadata?: Record<string, unknown>;
}

export interface TraceabilityGraph {
  requirement_id?: string | null;
  nodes: { id: string; label: string; type: string; metadata?: Record<string, unknown> }[];
  edges: { source: string; target: string; relation: string }[];
}

export interface GenerateGherkinResponse {
  requirement: string;
  reusable_steps: ReusableStep[];
  missing_steps: string[];
  generated_feature: string;
  context_used: number;
  traceability?: TraceabilityGraph | null;
}

export interface ReuseSuggestResponse {
  requirement: string;
  reusable_steps: ReusableStep[];
  total_candidates: number;
  reuse_ratio: number;
}

export interface GenerateCypressResponse {
  implementations: { step_pattern: string; implementation: string; reusable: boolean }[];
  full_code: string;
  reusable_snippets: string[];
}

export interface RequirementItem {
  id: string;
  external_id: string;
  title: string;
  description: string | null;
  source: string;
  status: string | null;
  acceptance_criteria: string | null;
  metadata: Record<string, unknown>;
}

export interface GherkinStepItem {
  id: string;
  step_text: string;
  step_type: string | null;
  file_path: string | null;
  tags: string[];
}

export interface RAGResult {
  id: string;
  source: string;
  content: string;
  score: number;
  metadata: Record<string, unknown>;
  tags: string[];
}

export interface IngestResponse {
  success: boolean;
  documents_indexed: number;
  duplicates_skipped: number;
  message: string;
  details?: Record<string, unknown>;
}

export const api = {
  getStats: () => fetchApi<DashboardStats>("/api/v1/dashboard/stats"),
  getHealth: () => fetchApi<{ status: string; openai_configured: boolean }>("/health"),

  listRequirements: (source?: string) =>
    fetchApi<RequirementItem[]>(
      `/api/v1/requirements${source ? `?source=${source}` : ""}`
    ),

  listGherkinSteps: () => fetchApi<GherkinStepItem[]>("/api/v1/gherkin-steps"),

  queryRAG: (query: string, collection?: string) =>
    fetchApi<{ results: RAGResult[]; total: number }>("/api/v1/rag/query", {
      method: "POST",
      body: JSON.stringify({ query, collection, top_k: 10 }),
    }),

  suggestReuse: (requirement: string, topK = 15) =>
    fetchApi<ReuseSuggestResponse>("/api/v1/reuse/suggest", {
      method: "POST",
      body: JSON.stringify({ requirement, top_k: topK, min_score: 0.45 }),
    }),

  ingestJira: () =>
    fetchApi<IngestResponse>("/api/v1/ingest/jira", {
      method: "POST",
      body: JSON.stringify({ max_results: 50 }),
    }),

  ingestCodebeamer: () =>
    fetchApi<IngestResponse>("/api/v1/ingest/codebeamer", {
      method: "POST",
      body: JSON.stringify({ max_results: 50 }),
    }),

  /** Selective index of external test-automation repository */
  ingestGitHub: (opts?: { owner?: string; repo?: string; changed_paths?: string[] }) =>
    fetchApi<IngestResponse>("/api/v1/ingest/github", {
      method: "POST",
      body: JSON.stringify(opts ?? {}),
    }),

  generateGherkin: (requirement: string, requirementId?: string) =>
    fetchApi<GenerateGherkinResponse>("/api/v1/generate/gherkin", {
      method: "POST",
      body: JSON.stringify({
        requirement,
        requirement_id: requirementId,
        include_context: true,
      }),
    }),

  /** Generate Cypress only for missing steps */
  generateCypress: (missingSteps: string[], requirement?: string) =>
    fetchApi<GenerateCypressResponse>("/api/v1/generate/cypress", {
      method: "POST",
      body: JSON.stringify({ gherkin_steps: missingSteps, requirement }),
    }),

  uploadFile: async (file: File, collection: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("collection", collection);
    const res = await fetch(`${API_BASE}/api/v1/ingest/local`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json() as Promise<IngestResponse>;
  },
};
