"use client";

import dynamic from "next/dynamic";

const Monaco = dynamic(() => import("@monaco-editor/react"), { ssr: false });

export function CodeEditor({
  value,
  language,
  onChange,
  height = "320px",
}: {
  value: string;
  language: "python" | "yaml";
  onChange: (value: string) => void;
  height?: string;
}) {
  return (
    <div className="overflow-hidden rounded-md border border-[var(--border)]">
      <Monaco
        height={height}
        language={language}
        value={value}
        onChange={(v) => onChange(v ?? "")}
        theme="vs-dark"
        options={{
          fontSize: 13,
          minimap: { enabled: false },
          scrollBeyondLastLine: false,
          wordWrap: "on",
        }}
      />
    </div>
  );
}
