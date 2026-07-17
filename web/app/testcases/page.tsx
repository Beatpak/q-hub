"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE_URL } from "@/lib/api";

type TestCaseSet = {
  id: string;
  name: string;
  source_figma_url: string | null;
  filename: string;
  uploaded_by: string | null;
  created_at: string;
  test_case_count: number;
};

type GenerateJob = {
  job_id: string;
  status: "running" | "done" | "failed";
  feature_name: string;
  error: string | null;
  set_id: string | null;
  test_case_count: number | null;
};

type Toast = {
  id: number;
  kind: "info" | "success" | "error";
  text: string;
};

const JOB_STORAGE_KEY = "qhub-tc-generate-job";
const REQUESTER_STORAGE_KEY = "qhub-requester-id";

function getRequesterId(): string {
  let id = localStorage.getItem(REQUESTER_STORAGE_KEY);
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem(REQUESTER_STORAGE_KEY, id);
  }
  return id;
}

export default function TestCasesPage() {
  const [sets, setSets] = useState<TestCaseSet[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [search, setSearch] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [showGenerate, setShowGenerate] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [genFeatureName, setGenFeatureName] = useState("");
  const [genFigmaUrl, setGenFigmaUrl] = useState("");
  const [genRequirement, setGenRequirement] = useState("");
  const [genError, setGenError] = useState<string | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const pollTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const toastIdRef = useRef(0);

  async function loadSets() {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/testcases/sets`, { cache: "no-store" });
      if (!res.ok) throw new Error("목록을 불러오지 못했습니다.");
      setSets(await res.json());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "알 수 없는 오류");
    } finally {
      setLoading(false);
    }
  }

  const pushToast = useCallback((kind: Toast["kind"], text: string, autoDismissMs?: number) => {
    const id = ++toastIdRef.current;
    setToasts((prev) => [...prev, { id, kind, text }]);
    if (autoDismissMs) {
      setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), autoDismissMs);
    }
  }, []);

  const dismissToast = (id: number) => setToasts((prev) => prev.filter((t) => t.id !== id));

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    localStorage.removeItem(JOB_STORAGE_KEY);
  }, []);

  const startPolling = useCallback(
    (jobId: string) => {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
      localStorage.setItem(JOB_STORAGE_KEY, jobId);

      const poll = async () => {
        try {
          const res = await fetch(`${API_BASE_URL}/testcases/generate/jobs/${jobId}`, { cache: "no-store" });
          if (res.status === 404) {
            // API 재시작 등으로 잡이 사라진 경우
            stopPolling();
            return;
          }
          if (!res.ok) return;
          const job: GenerateJob = await res.json();
          if (job.status === "done") {
            stopPolling();
            pushToast("success", `'${job.feature_name}' TC ${job.test_case_count}건 생성이 완료됐어요.`, 8000);
            await loadSets();
          } else if (job.status === "failed") {
            stopPolling();
            pushToast("error", job.error ?? "TC 생성에 실패했습니다.");
          }
        } catch {
          // 네트워크 일시 오류는 다음 폴링에서 재시도
        }
      };

      poll();
      pollTimerRef.current = setInterval(poll, 4000);
    },
    [pushToast, stopPolling]
  );

  useEffect(() => {
    loadSets();
    const activeJob = localStorage.getItem(JOB_STORAGE_KEY);
    if (activeJob) startPolling(activeJob);
    return () => {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const query = search.trim().toLowerCase();
  const filteredSets = query
    ? sets.filter((s) =>
        [s.name, s.filename, s.uploaded_by ?? ""].some((v) => v.toLowerCase().includes(query))
      )
    : sets;

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(`${API_BASE_URL}/testcases/upload`, { method: "POST", body: formData });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "업로드에 실패했습니다.");
      }
      await loadSets();
    } catch (err) {
      setError(err instanceof Error ? err.message : "업로드 중 오류가 발생했습니다.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    setGenerating(true);
    setGenError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/testcases/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          feature_name: genFeatureName,
          requirement_text: genRequirement,
          figma_url: genFigmaUrl.trim() || null,
          requester_id: getRequesterId(),
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "TC 생성 요청에 실패했습니다.");
      }
      const job: GenerateJob = await res.json();
      setShowGenerate(false);
      setGenFeatureName("");
      setGenFigmaUrl("");
      setGenRequirement("");
      pushToast("info", "TC 작성엔 시간이 걸릴 수 있어요. 완료되면 알려드릴게요.", 6000);
      startPolling(job.job_id);
    } catch (err) {
      setGenError(err instanceof Error ? err.message : "TC 생성 요청 중 오류가 발생했습니다.");
    } finally {
      setGenerating(false);
    }
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">테스트케이스</h1>
        <div className="flex items-center gap-2">
        <button
          onClick={() => setShowGenerate(true)}
          className="rounded-md bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700"
        >
          TC 생성
        </button>
        <label className="cursor-pointer rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
          {uploading ? "업로드 중..." : "CSV 업로드"}
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv"
            className="hidden"
            onChange={handleUpload}
            disabled={uploading}
          />
        </label>
        </div>
      </div>

      {showGenerate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <form
            onSubmit={handleGenerate}
            className="w-full max-w-2xl rounded-lg border border-[var(--border)] bg-[var(--background)] p-6 shadow-xl"
          >
            <h2 className="mb-1 text-lg font-semibold">TC 생성</h2>
            <p className="mb-4 text-sm text-[var(--muted)]">
              요구사항을 입력하면 tc-writer 스킬 규칙에 따라 표준 9컬럼 TC를 생성하고 목록에 등록합니다.
            </p>

            {genError && (
              <div className="mb-3 max-h-60 overflow-y-auto whitespace-pre-wrap rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
                {genError}
              </div>
            )}

            <label className="mb-3 block text-sm">
              <span className="mb-1 block font-medium">기능명 *</span>
              <input
                value={genFeatureName}
                onChange={(e) => setGenFeatureName(e.target.value)}
                required
                placeholder="예: 마트 관리"
                className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2"
                disabled={generating}
              />
            </label>

            <label className="mb-3 block text-sm">
              <span className="mb-1 block font-medium">Figma 링크 (선택)</span>
              <input
                value={genFigmaUrl}
                onChange={(e) => setGenFigmaUrl(e.target.value)}
                placeholder="https://www.figma.com/..."
                className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2"
                disabled={generating}
              />
              <span className="mt-1 block text-xs text-[var(--muted)]">
                링크는 세트의 출처로 저장됩니다. 요구사항 내용은 아래 텍스트로 입력해주세요.
              </span>
            </label>

            <label className="mb-4 block text-sm">
              <span className="mb-1 block font-medium">요구사항 *</span>
              <textarea
                value={genRequirement}
                onChange={(e) => setGenRequirement(e.target.value)}
                required
                rows={10}
                placeholder="화면 구성, 동작 조건, 정책/제약사항, 에러 메시지 문구 등을 붙여넣어 주세요."
                className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2 font-mono text-xs"
                disabled={generating}
              />
            </label>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowGenerate(false)}
                disabled={generating}
                className="rounded-md border border-[var(--border)] px-4 py-2 text-sm hover:bg-[var(--surface)]"
              >
                취소
              </button>
              <button
                type="submit"
                disabled={generating}
                className="rounded-md bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
              >
                {generating ? "요청 중..." : "생성"}
              </button>
            </div>
          </form>
        </div>
      )}

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {!loading && sets.length > 0 && (
        <div className="mb-4">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="기능명, 파일명, 업로드자로 검색"
            className="w-full max-w-sm rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm"
          />
        </div>
      )}

      {loading ? (
        <p className="text-[var(--muted)]">불러오는 중...</p>
      ) : sets.length === 0 ? (
        <p className="text-[var(--muted)]">
          업로드된 테스트케이스가 없습니다. tc-writer 스킬로 생성한 CSV를 업로드해주세요.
        </p>
      ) : filteredSets.length === 0 ? (
        <p className="text-[var(--muted)]">&ldquo;{search}&rdquo; 검색 결과가 없습니다.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
          <table className="w-full text-sm">
            <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
              <tr>
                <th className="px-4 py-2 font-medium">기능명</th>
                <th className="px-4 py-2 font-medium">TC 수</th>
                <th className="px-4 py-2 font-medium">Figma</th>
                <th className="px-4 py-2 font-medium">업로드자</th>
                <th className="px-4 py-2 font-medium">업로드일</th>
              </tr>
            </thead>
            <tbody>
              {filteredSets.map((s) => (
                <tr key={s.id} className="border-t border-[var(--border)] hover:bg-[var(--surface)]">
                  <td className="px-4 py-2">
                    <Link href={`/testcases/${s.id}`} className="font-medium text-blue-600 hover:underline dark:text-blue-400">
                      {s.name}
                    </Link>
                    <div className="text-xs text-[var(--muted)]">{s.filename}</div>
                  </td>
                  <td className="px-4 py-2">{s.test_case_count}</td>
                  <td className="px-4 py-2">
                    {s.source_figma_url ? (
                      <a
                        href={s.source_figma_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-blue-600 hover:underline dark:text-blue-400"
                      >
                        링크
                      </a>
                    ) : (
                      <span className="text-[var(--muted)]">-</span>
                    )}
                  </td>
                  <td className="px-4 py-2">{s.uploaded_by ?? "-"}</td>
                  <td className="px-4 py-2 text-[var(--muted)]">
                    {new Date(s.created_at).toLocaleString("ko-KR")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {toasts.length > 0 && (
        <div className="fixed bottom-4 right-4 z-50 flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-2">
          {toasts.map((t) => (
            <div
              key={t.id}
              className={`flex items-start justify-between gap-3 rounded-md border px-4 py-3 text-sm shadow-lg ${
                t.kind === "success"
                  ? "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
                  : t.kind === "error"
                    ? "border-red-300 bg-red-50 text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300"
                    : "border-blue-300 bg-blue-50 text-blue-800 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-300"
              }`}
            >
              <span className="max-h-48 overflow-y-auto whitespace-pre-wrap">{t.text}</span>
              <button
                onClick={() => dismissToast(t.id)}
                className="shrink-0 text-xs opacity-60 hover:opacity-100"
                aria-label="닫기"
              >
                ✕
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
