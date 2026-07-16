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
  const fileInputRef = useRef<HTMLInputElement>(null);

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

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">테스트케이스</h1>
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

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-[var(--muted)]">불러오는 중...</p>
      ) : sets.length === 0 ? (
        <p className="text-[var(--muted)]">
          업로드된 테스트케이스가 없습니다. tc-writer 스킬로 생성한 CSV를 업로드해주세요.
        </p>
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
              {sets.map((s) => (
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
