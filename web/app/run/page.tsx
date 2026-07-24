"use client";

import { useCallback, useEffect, useState } from "react";
import { authFetch } from "@/lib/api";

type TestCaseSet = { id: string; name: string; test_case_count: number };
type TestCase = { id: string; no: number; title: string; depth1: string | null };
type RunConfig = {
  id: string;
  name: string;
  base_url: string;
  env_vars: Record<string, string>;
  framework: string;
  executor: string;
  jenkins_job_name: string | null;
};
type Run = {
  id: string;
  config_id: string;
  config_name: string | null;
  executor: string | null;
  scope: { set_ids: string[]; test_case_ids: string[]; tags: string[] };
  trigger_type: string;
  jenkins_build_number: number | null;
  jenkins_queue_id: number | null;
  status: string;
  error_message: string | null;
  created_at: string;
};

const FRAMEWORKS = ["playwright-pytest", "maestro"] as const;

function EnvVarsEditor({
  value,
  onChange,
}: {
  value: [string, string][];
  onChange: (v: [string, string][]) => void;
}) {
  return (
    <div className="flex flex-col gap-2">
      {value.map(([k, v], i) => (
        <div key={i} className="flex gap-2">
          <input
            className="w-1/3 rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
            placeholder="KEY"
            value={k}
            onChange={(e) => {
              const next = [...value];
              next[i] = [e.target.value, v];
              onChange(next);
            }}
          />
          <input
            className="flex-1 rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
            placeholder="VALUE"
            value={v}
            onChange={(e) => {
              const next = [...value];
              next[i] = [k, e.target.value];
              onChange(next);
            }}
          />
          <button
            type="button"
            className="text-xs text-red-600 hover:underline dark:text-red-400"
            onClick={() => onChange(value.filter((_, idx) => idx !== i))}
          >
            삭제
          </button>
        </div>
      ))}
      <button
        type="button"
        className="self-start text-xs text-blue-600 hover:underline dark:text-blue-400"
        onClick={() => onChange([...value, ["", ""]])}
      >
        + 환경변수 추가
      </button>
    </div>
  );
}

export default function RunPage() {
  const [configs, setConfigs] = useState<RunConfig[]>([]);
  const [configId, setConfigId] = useState<string>("");
  const [showNewConfig, setShowNewConfig] = useState(false);
  const [newConfig, setNewConfig] = useState({
    name: "",
    base_url: "",
    framework: "playwright-pytest" as (typeof FRAMEWORKS)[number],
    executor: "local" as "local" | "jenkins",
    jenkins_job_name: "",
  });
  const [envVars, setEnvVars] = useState<[string, string][]>([]);

  const [sets, setSets] = useState<TestCaseSet[]>([]);
  const [setId, setSetId] = useState<string>("");
  const [scopeMode, setScopeMode] = useState<"all" | "specific">("all");
  const [testCases, setTestCases] = useState<TestCase[]>([]);
  const [selectedTcIds, setSelectedTcIds] = useState<Set<string>>(new Set());

  const [triggering, setTriggering] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recentRuns, setRecentRuns] = useState<Run[]>([]);

  const loadConfigs = useCallback(() => {
    authFetch("/run-configs")
      .then((r) => r.json())
      .then((d: RunConfig[]) => {
        setConfigs(d);
        if (d.length > 0) setConfigId((current) => current || d[0].id);
      });
  }, []);

  const loadRecentRuns = useCallback(() => {
    authFetch("/runs")
      .then((r) => r.json())
      .then((d: Run[]) => setRecentRuns(d.slice(0, 5)));
  }, []);

  useEffect(() => {
    loadConfigs();
    loadRecentRuns();
    authFetch("/testcases/sets")
      .then((r) => r.json())
      .then((d: TestCaseSet[]) => {
        setSets(d);
        if (d.length > 0) setSetId(d[0].id);
      });
  }, [loadConfigs, loadRecentRuns]);

  useEffect(() => {
    if (!setId) return;
    setSelectedTcIds(new Set());
    authFetch(`/testcases/sets/${setId}`)
      .then((r) => r.json())
      .then((d: { test_cases: TestCase[] }) => setTestCases(d.test_cases));
  }, [setId]);

  async function handleCreateConfig() {
    const env_vars = Object.fromEntries(envVars.filter(([k]) => k.trim() !== ""));
    const res = await authFetch("/run-configs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...newConfig,
        jenkins_job_name: newConfig.executor === "jenkins" ? newConfig.jenkins_job_name : null,
        env_vars,
      }),
    });
    if (res.ok) {
      const created: RunConfig = await res.json();
      loadConfigs();
      setConfigId(created.id);
      setShowNewConfig(false);
      setNewConfig({ name: "", base_url: "", framework: "playwright-pytest", executor: "local", jenkins_job_name: "" });
      setEnvVars([]);
    }
  }

  async function handleTrigger() {
    if (!configId) return;
    setTriggering(true);
    setError(null);
    try {
      const scope =
        scopeMode === "all"
          ? { set_ids: [setId], test_case_ids: [], tags: [] }
          : { set_ids: [], test_case_ids: Array.from(selectedTcIds), tags: [] };

      const res = await authFetch("/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config_id: configId, scope }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "실행 트리거에 실패했습니다.");
      }
      loadRecentRuns();
    } catch (e) {
      setError(e instanceof Error ? e.message : "알 수 없는 오류");
    } finally {
      setTriggering(false);
    }
  }

  const selectedConfig = configs.find((c) => c.id === configId);

  return (
    <div>
      <h1 className="mb-4 text-2xl font-semibold">실행</h1>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-lg border border-[var(--border)] p-4">
          <h2 className="mb-3 font-medium">1. 실행 설정 (환경변수)</h2>
          <div className="flex items-center gap-2">
            <select
              className="flex-1 rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1.5 text-sm"
              value={configId}
              onChange={(e) => setConfigId(e.target.value)}
            >
              {configs.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} · {c.base_url} · {c.framework}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="whitespace-nowrap text-xs text-blue-600 hover:underline dark:text-blue-400"
              onClick={() => setShowNewConfig((s) => !s)}
            >
              {showNewConfig ? "취소" : "+ 새 설정"}
            </button>
          </div>

          {selectedConfig && !showNewConfig && (
            <div className="mt-3 rounded-md bg-[var(--surface)] p-3 text-xs text-[var(--muted)]">
              <div>실행자: {selectedConfig.executor === "jenkins" ? "Jenkins" : "로컬"}</div>
              {selectedConfig.executor === "jenkins" && (
                <div>Jenkins Job: {selectedConfig.jenkins_job_name}</div>
              )}
              <div>env: {JSON.stringify(selectedConfig.env_vars)}</div>
            </div>
          )}

          {showNewConfig && (
            <div className="mt-3 flex flex-col gap-2 rounded-md bg-[var(--surface)] p-3">
              <input
                className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
                placeholder="설정 이름 (예: Staging Web)"
                value={newConfig.name}
                onChange={(e) => setNewConfig((c) => ({ ...c, name: e.target.value }))}
              />
              <input
                className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
                placeholder="Base URL (예: https://staging.example.com)"
                value={newConfig.base_url}
                onChange={(e) => setNewConfig((c) => ({ ...c, base_url: e.target.value }))}
              />
              <select
                className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
                value={newConfig.framework}
                onChange={(e) => setNewConfig((c) => ({ ...c, framework: e.target.value as typeof newConfig.framework }))}
              >
                {FRAMEWORKS.map((f) => (
                  <option key={f} value={f}>{f}</option>
                ))}
              </select>
              <select
                className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
                value={newConfig.executor}
                onChange={(e) => setNewConfig((c) => ({ ...c, executor: e.target.value as "local" | "jenkins" }))}
              >
                <option value="local">로컬 (API 서버에서 직접 실행)</option>
                <option value="jenkins">Jenkins</option>
              </select>
              {newConfig.executor === "jenkins" && (
                <input
                  className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
                  placeholder="Jenkins Job 이름 (예: qa-web-e2e)"
                  value={newConfig.jenkins_job_name}
                  onChange={(e) => setNewConfig((c) => ({ ...c, jenkins_job_name: e.target.value }))}
                />
              )}
              <EnvVarsEditor value={envVars} onChange={setEnvVars} />
              <button
                type="button"
                onClick={handleCreateConfig}
                className="self-start rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
              >
                설정 저장
              </button>
            </div>
          )}
        </section>

        <section className="rounded-lg border border-[var(--border)] p-4">
          <h2 className="mb-3 font-medium">2. 실행 범위</h2>
          <select
            className="mb-2 w-full rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1.5 text-sm"
            value={setId}
            onChange={(e) => setSetId(e.target.value)}
          >
            {sets.map((s) => (
              <option key={s.id} value={s.id}>{s.name} ({s.test_case_count})</option>
            ))}
          </select>

          <div className="mb-2 flex gap-4 text-sm">
            <label className="flex items-center gap-1">
              <input type="radio" checked={scopeMode === "all"} onChange={() => setScopeMode("all")} />
              세트 전체
            </label>
            <label className="flex items-center gap-1">
              <input type="radio" checked={scopeMode === "specific"} onChange={() => setScopeMode("specific")} />
              특정 TC 선택 ({selectedTcIds.size}건)
            </label>
          </div>

          {scopeMode === "specific" && (
            <div className="max-h-64 overflow-y-auto rounded-md border border-[var(--border)]">
              {testCases.map((tc) => (
                <label key={tc.id} className="flex items-center gap-2 border-b border-[var(--border)] px-2 py-1 text-sm last:border-b-0 hover:bg-[var(--surface)]">
                  <input
                    type="checkbox"
                    checked={selectedTcIds.has(tc.id)}
                    onChange={() =>
                      setSelectedTcIds((s) => {
                        const next = new Set(s);
                        if (next.has(tc.id)) next.delete(tc.id);
                        else next.add(tc.id);
                        return next;
                      })
                    }
                  />
                  <span className="text-[var(--muted)]">#{tc.no}</span>
                  {tc.title}
                </label>
              ))}
            </div>
          )}
        </section>
      </div>

      {error && (
        <div className="mt-4 rounded-md border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      <button
        onClick={handleTrigger}
        disabled={!configId || triggering || (scopeMode === "specific" && selectedTcIds.size === 0)}
        className="mt-4 rounded-md bg-green-600 px-5 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
      >
        {triggering ? "실행 요청 중..." : "▶ 자동화 실행"}
      </button>

      <div className="mt-8">
        <h2 className="mb-2 font-medium">최근 실행</h2>
        <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
          <table className="w-full text-sm">
            <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
              <tr>
                <th className="px-3 py-2 font-medium">설정</th>
                <th className="px-3 py-2 font-medium">트리거</th>
                <th className="px-3 py-2 font-medium">실행자</th>
                <th className="px-3 py-2 font-medium">상태</th>
                <th className="px-3 py-2 font-medium">요청 시각</th>
              </tr>
            </thead>
            <tbody>
              {recentRuns.map((r) => (
                <tr key={r.id} className="border-t border-[var(--border)]">
                  <td className="px-3 py-2">{r.config_name}</td>
                  <td className="px-3 py-2">{r.trigger_type}</td>
                  <td className="px-3 py-2 text-[var(--muted)]">
                    {r.executor === "jenkins"
                      ? `Jenkins ${r.jenkins_build_number ?? r.jenkins_queue_id ?? "-"}`
                      : "로컬"}
                  </td>
                  <td className="px-3 py-2">
                    <span
                      className={`rounded px-2 py-0.5 text-xs ${
                        r.status === "error"
                          ? "bg-red-500/10 text-red-600 dark:text-red-400"
                          : r.status === "passed"
                            ? "bg-green-500/10 text-green-600 dark:text-green-400"
                            : "bg-yellow-500/10 text-yellow-600 dark:text-yellow-400"
                      }`}
                    >
                      {r.status}
                    </span>
                    {r.status === "error" && r.error_message && (
                      <div className="mt-1 max-w-xs text-xs text-red-600 dark:text-red-400" title={r.error_message}>
                        {r.error_message.length > 80 ? `${r.error_message.slice(0, 80)}…` : r.error_message}
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2 text-[var(--muted)]">{new Date(r.created_at).toLocaleString("ko-KR")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
