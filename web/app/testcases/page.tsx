"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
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
  const [questionsMd, setQuestionsMd] = useState<string | null>(null);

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

  useEffect(() => {
    loadSets();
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
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "TC 생성에 실패했습니다.");
      }
      const body = await res.json();
      setQuestionsMd(body.questions_md ?? null);
      setShowGenerate(false);
      setGenFeatureName("");
      setGenFigmaUrl("");
      setGenRequirement("");
      await loadSets();
    } catch (err) {
      setGenError(err instanceof Error ? err.message : "TC 생성 중 오류가 발생했습니다.");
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

      {questionsMd && (
        <div className="mb-4 rounded-md border border-amber-300 bg-amber-50 px-4 py-3 text-sm dark:border-amber-900 dark:bg-amber-950">
          <div className="mb-1 flex items-center justify-between">
            <span className="font-medium text-amber-800 dark:text-amber-300">
              생성 중 확인이 필요한 질문이 있습니다
            </span>
            <button
              onClick={() => setQuestionsMd(null)}
              className="text-xs text-amber-700 hover:underline dark:text-amber-400"
            >
              닫기
            </button>
          </div>
          <pre className="whitespace-pre-wrap font-sans text-amber-900 dark:text-amber-200">{questionsMd}</pre>
        </div>
      )}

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
              <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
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
                {generating ? "생성 중... (최대 1~2분)" : "생성"}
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
    </div>
  );
}
