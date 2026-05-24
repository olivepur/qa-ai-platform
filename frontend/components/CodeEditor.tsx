"use client";

import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { vscDarkPlus } from "react-syntax-highlighter/dist/esm/styles/prism";

interface CodeEditorProps {
  code: string;
  language?: string;
  title?: string;
}

export function CodeEditor({ code, language = "gherkin", title }: CodeEditorProps) {
  return (
    <div className="rounded-lg border border-border overflow-hidden">
      {title && (
        <div className="px-4 py-2 bg-muted/50 border-b border-border text-sm text-muted-foreground font-mono">
          {title}
        </div>
      )}
      <SyntaxHighlighter
        language={language}
        style={vscDarkPlus}
        customStyle={{
          margin: 0,
          padding: "1rem",
          background: "hsl(222 47% 8%)",
          fontSize: "0.875rem",
        }}
        showLineNumbers
      >
        {code || "// No content generated yet"}
      </SyntaxHighlighter>
    </div>
  );
}
