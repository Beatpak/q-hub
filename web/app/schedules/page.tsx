"use client";

import { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";

type RunConfig = { id: string; name: string };
type Schedule = {
  id: string;
  name: string;
  cron: string;
  config_id: string;
  config_name: string | null;
  scope: { set_ids: string[]; test_case_ids: string[]; tags: string[] };
  enabled: boolean;
};
type TestCaseSet = { id: string; name: string };

const CRON_PRESETS = [
  { label: "매시간", value: "0 * * * *" },
  { label: "매일 오전 9시", value: "0 9 * * *" },
  { label: "매일 자정", value: "0 0 * * *" },
  { label: "평일 오전 9시", value: "0 9 * * 1-5" },
  { label: "직접 입력", value: "custom" },
];

export default function SchedulesPage() {
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [configs, setConfigs] = useState<RunConfig[]>([]);
  const [sets, setSets] = useState<TestCaseSet[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: "", cronPreset: "0 9 * * *", cronCustom: "", configId: "", setId: "" });
  const [error, setError] = useState<string | null>(null);

  function loadSchedules() {
    fetch(`${API_BASE_URL}/schedules`, { cache: "no-store" })
      .then((r) => r.json())
      .then(setSchedules);
  }

  useEffect(() => {
    loadSchedules();
    fetch(`${API_BASE_URL}/run-configs`, { cache: "no-store" })
      .then((r) => r.json())
      .then((d: RunConfig[]) => {
        setConfigs(d);
        if (d.length > 0) setForm((f) => ({ ...f, configId: d[0].id }));
      });
    fetch(`${API_BASE_URL}/testcases/sets`, { cache: "no-store" })
      .then((r) => r.json())
      .then((d: TestCaseSet[]) => {
        setSets(d);
        if (d.length > 0) setForm((f) => ({ ...f, setId: d[0].id }));
      });
  }, []);

  async function handleCreate() {
    setError(null);
    const cron = form.cronPreset === "custom" ? form.cronCustom : form.cronPreset;
    try {
      const res = await fetch(`${API_BASE_URL}/schedules`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: form.name,
          cron,
          config_id: form.configId,
          scope: { set_ids: [form.setId], test_case_ids: [], tags: [] },
          enabled: true,
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "스케줄 생성에 실패했습니다.");
      }
      setShowForm(false);
      setForm((f) => ({ ...f, name: "" }));
      loadSchedules();
    } catch (e) {
      setError(e instanceof Error ? e.message : "알 수 없는 오류");
    }
  }

  async function handleToggle(s: Schedule) {
    await fetch(`${API_BASE_URL}/schedules/${s.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: s.name,
        cron: s.cron,
        config_id: s.config_id,
        scope: s.scope,
        enabled: !s.enabled,
      }),
    });
    loadSchedules();
  }

  async function handleDelete(id: string) {
    await fetch(`${API_BASE_URL}/schedules/${id}`, { method: "DELETE" });
    loadSchedules();
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">스케줄</h1>
        <button
          onClick={() => setShowForm((s) => !s)}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          {showForm ? "취소" : "+ 스케줄 등록"}
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {showForm && (
        <div className="mb-6 flex flex-col gap-2 rounded-lg border border-[var(--border)] p-4">
          <input
            className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1.5 text-sm"
            placeholder="스케줄 이름 (예: 대시보드 매일 회귀)"
            value={form.name}
            onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
          />
          <select
            className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1.5 text-sm"
            value={form.configId}
            onChange={(e) => setForm((f) => ({ ...f, configId: e.target.value }))}
          >
            {configs.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
          <select
            className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1.5 text-sm"
            value={form.setId}
            onChange={(e) => setForm((f) => ({ ...f, setId: e.target.value }))}
          >
            {sets.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <select
            className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1.5 text-sm"
            value={form.cronPreset}
            onChange={(e) => setForm((f) => ({ ...f, cronPreset: e.target.value }))}
          >
            {CRON_PRESETS.map((p) => (
              <option key={p.value} value={p.value}>{p.label}</option>
            ))}
          </select>
          {form.cronPreset === "custom" && (
            <input
              className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1.5 text-sm"
              placeholder="cron 표현식 (예: */15 * * * *)"
              value={form.cronCustom}
              onChange={(e) => setForm((f) => ({ ...f, cronCustom: e.target.value }))}
            />
          )}
          <button
            onClick={handleCreate}
            disabled={!form.name || !form.configId || !form.setId}
            className="self-start rounded-md bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            등록
          </button>
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
        <table className="w-full text-sm">
          <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
            <tr>
              <th className="px-3 py-2 font-medium">이름</th>
              <th className="px-3 py-2 font-medium">주기(cron)</th>
              <th className="px-3 py-2 font-medium">실행 설정</th>
              <th className="px-3 py-2 font-medium">활성</th>
              <th className="px-3 py-2 font-medium">관리</th>
            </tr>
          </thead>
          <tbody>
            {schedules.map((s) => (
              <tr key={s.id} className="border-t border-[var(--border)]">
                <td className="px-3 py-2">{s.name}</td>
                <td className="px-3 py-2 font-mono text-xs text-[var(--muted)]">{s.cron}</td>
                <td className="px-3 py-2">{s.config_name}</td>
                <td className="px-3 py-2">
                  <button
                    onClick={() => handleToggle(s)}
                    className={`rounded px-2 py-0.5 text-xs ${
                      s.enabled
                        ? "bg-green-500/10 text-green-600 dark:text-green-400"
                        : "bg-gray-500/10 text-gray-500"
                    }`}
                  >
                    {s.enabled ? "ON" : "OFF"}
                  </button>
                </td>
                <td className="px-3 py-2">
                  <button
                    onClick={() => handleDelete(s.id)}
                    className="text-xs text-red-600 hover:underline dark:text-red-400"
                  >
                    삭제
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
