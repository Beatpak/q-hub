"use client";

import { Fragment, useEffect, useMemo, useState } from "react";
import { CodeEditor } from "@/components/CodeEditor";
import { API_BASE_URL } from "@/lib/api";

type TestCaseSet = { id: string; name: string; test_case_count: number };
type TestCase = {
  id: string;
  no: number;
  title: string;
  depth1: string | null;
  is_automated: boolean;
  framework: string | null;
};
type AutomationScript = {
  id: string;
  test_case_id: string;
  test_case_title: string | null;
  test_case_no: number | null;
  framework: string;
  file_path: string | null;
  code: string;
  status: string;
  generated_at: string;
};

const FRAMEWORKS = [
  { value: "playwright-pytest", label: "playwright-pytest (웹)" },
  { value: "maestro", label: "maestro (앱)" },
] as const;

export default function ScriptsPage() {
  const [sets, setSets] = useState<TestCaseSet[]>([]);
  const [setId, setSetId] = useState<string>("");
  const [testCases, setTestCases] = useState<TestCase[]>([]);
  const [scripts, setScripts] = useState<Record<string, AutomationScript>>({});
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [framework, setFramework] = useState<(typeof FRAMEWORKS)[number]["value"]>("playwright-pytest");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE_URL}/testcases/sets`, { cache: "no-store" })
      .then((r) => r.json())
      .then((d: TestCaseSet[]) => {
        setSets(d);
        if (d.length > 0) setSetId(d[0].id);
      });
  }, []);

  useEffect(() => {
    if (!setId) return;
    setSelected(new Set());
    setExpanded(null);
    Promise.all([
      fetch(`${API_BASE_URL}/testcases/sets/${setId}`, { cache: "no-store" }).then((r) => r.json()),
      fetch(`${API_BASE_URL}/scripts?set_id=${setId}`, { cache: "no-store" }).then((r) => r.json()),
    ]).then(([setDetail, scriptList]: [{ test_cases: TestCase[] }, AutomationScript[]]) => {
      setTestCases(setDetail.test_cases);
      const byTc: Record<string, AutomationScript> = {};
      for (const s of scriptList) byTc[s.test_case_id] = s;
      setScripts(byTc);
    });
  }, [setId]);

  const allSelected = useMemo(() => testCases.length > 0 && selected.size === testCases.length, [testCases, selected]);

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(testCases.map((tc) => tc.id)));
  }

  function toggleOne(id: string) {
    setSelected((s) => {
      const next = new Set(s);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function handleGenerate() {
    if (selected.size === 0) return;
    setGenerating(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/scripts/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ test_case_ids: Array.from(selected), framework }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "코드 생성에 실패했습니다.");
      }
      const generated: AutomationScript[] = await res.json();
      setScripts((prev) => {
        const next = { ...prev };
        for (const s of generated) next[s.test_case_id] = s;
        return next;
      });
      setTestCases((prev) =>
        prev.map((tc) => (selected.has(tc.id) ? { ...tc, is_automated: true, framework } : tc))
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "알 수 없는 오류");
    } finally {
      setGenerating(false);
    }
  }

  async function handleSave(script: AutomationScript, code: string, status: string) {
    setSaving(script.id);
    try {
      const res = await fetch(`${API_BASE_URL}/scripts/${script.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code, status }),
      });
      if (!res.ok) throw new Error("저장에 실패했습니다.");
      const updated: AutomationScript = await res.json();
      setScripts((prev) => ({ ...prev, [updated.test_case_id]: updated }));
    } catch (e) {
      setError(e instanceof Error ? e.message : "알 수 없는 오류");
    } finally {
      setSaving(null);
    }
  }

  return (
    <div>
      <h1 className="mb-4 text-2xl font-semibold">자동화 코드</h1>

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <select
          className="rounded-md border border-[var(--border)] bg-[var(--background)] px-3 py-1.5 text-sm"
          value={setId}
          onChange={(e) => setSetId(e.target.value)}
        >
          {sets.map((s) => (
            <option key={s.id} value={s.id}>{s.name} ({s.test_case_count})</option>
          ))}
        </select>

        <select
          className="rounded-md border border-[var(--border)] bg-[var(--background)] px-3 py-1.5 text-sm"
          value={framework}
          onChange={(e) => setFramework(e.target.value as typeof framework)}
        >
          {FRAMEWORKS.map((f) => (
            <option key={f.value} value={f.value}>{f.label}</option>
          ))}
        </select>

        <button
          onClick={handleGenerate}
          disabled={selected.size === 0 || generating}
          className="rounded-md bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {generating ? "생성 중..." : `선택한 ${selected.size}건 코드 생성`}
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-lg border border-[var(--border)]">
        <table className="w-full text-sm">
          <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
            <tr>
              <th className="w-10 px-3 py-2">
                <input type="checkbox" checked={allSelected} onChange={toggleAll} />
              </th>
              <th className="w-14 px-3 py-2 font-medium">No.</th>
              <th className="px-3 py-2 font-medium">제목</th>
              <th className="w-40 px-3 py-2 font-medium">자동화 상태</th>
              <th className="w-20 px-3 py-2 font-medium">코드</th>
            </tr>
          </thead>
          <tbody>
            {testCases.map((tc) => {
              const script = scripts[tc.id];
              const isExpanded = expanded === tc.id;
              return (
                <Fragment key={tc.id}>
                  <tr className="border-t border-[var(--border)] hover:bg-[var(--surface)]">
                    <td className="px-3 py-2">
                      <input type="checkbox" checked={selected.has(tc.id)} onChange={() => toggleOne(tc.id)} />
                    </td>
                    <td className="px-3 py-2">{tc.no}</td>
                    <td className="px-3 py-2">{tc.title}</td>
                    <td className="px-3 py-2">
                      {tc.is_automated ? (
                        <span className="rounded bg-green-500/10 px-2 py-0.5 text-xs text-green-600 dark:text-green-400">
                          {tc.framework}
                        </span>
                      ) : (
                        <span className="text-xs text-[var(--muted)]">미자동화</span>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      {script ? (
                        <button
                          className="text-blue-600 hover:underline dark:text-blue-400"
                          onClick={() => setExpanded(isExpanded ? null : tc.id)}
                        >
                          {isExpanded ? "닫기" : "보기"}
                        </button>
                      ) : (
                        <span className="text-[var(--muted)]">-</span>
                      )}
                    </td>
                  </tr>
                  {isExpanded && script && (
                    <tr>
                      <td colSpan={5} className="border-t border-[var(--border)] bg-[var(--surface)] p-3">
                        <ScriptEditor script={script} saving={saving === script.id} onSave={handleSave} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ScriptEditor({
  script,
  saving,
  onSave,
}: {
  script: AutomationScript;
  saving: boolean;
  onSave: (script: AutomationScript, code: string, status: string) => void;
}) {
  const [code, setCode] = useState(script.code);
  const [status, setStatus] = useState(script.status);

  useEffect(() => {
    setCode(script.code);
    setStatus(script.status);
  }, [script.id, script.code, script.status]);

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <span className="text-xs text-[var(--muted)]">{script.file_path}</span>
        <div className="flex items-center gap-2">
          <select
            className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-xs"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="draft">draft</option>
            <option value="ready">ready</option>
          </select>
          <button
            onClick={() => onSave(script, code, status)}
            disabled={saving}
            className="rounded-md bg-blue-600 px-3 py-1 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {saving ? "저장 중..." : "저장"}
          </button>
        </div>
      </div>
      <CodeEditor
        value={code}
        language={script.framework === "playwright-pytest" ? "python" : "yaml"}
        onChange={setCode}
      />
    </div>
  );
}
