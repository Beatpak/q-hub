"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE_URL } from "@/lib/api";

type TcFolder = {
  id: string;
  name: string;
  parent_id: string | null;
  created_at: string;
  set_count: number;
};

type TestCaseSet = {
  id: string;
  name: string;
  folder_id: string | null;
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

type MoveTarget =
  | { kind: "folder"; item: TcFolder }
  | { kind: "set"; item: TestCaseSet };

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

  const [folders, setFolders] = useState<TcFolder[]>([]);
  // 현재 열려 있는 폴더 (null = 최상위)
  const [currentFolder, setCurrentFolder] = useState<string | null>(null);
  const [creatingFolder, setCreatingFolder] = useState(false);
  const [newFolderName, setNewFolderName] = useState("");
  const [moveTarget, setMoveTarget] = useState<MoveTarget | null>(null);
  const [moveDestination, setMoveDestination] = useState<string | null>(null);
  const [moving, setMoving] = useState(false);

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

  async function loadFolders() {
    try {
      const res = await fetch(`${API_BASE_URL}/testcases/folders`, { cache: "no-store" });
      if (res.ok) setFolders(await res.json());
    } catch {
      // 폴더 목록 실패는 치명적이지 않으므로 무시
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
            stopPolling();
            const message = "진행 중인 TC 생성 작업을 찾을 수 없습니다. 입력 내용을 확인한 뒤 다시 시도해주세요.";
            setGenerating(false);
            setShowGenerate(true);
            setGenError(message);
            pushToast("error", message);
            return;
          }
          if (!res.ok) return;
          const job: GenerateJob = await res.json();
          if (job.status === "done") {
            stopPolling();
            setGenerating(false);
            setShowGenerate(false);
            setGenFeatureName("");
            setGenFigmaUrl("");
            setGenRequirement("");
            setGenError(null);
            pushToast("success", `'${job.feature_name}' TC ${job.test_case_count}건 생성이 완료됐어요.`, 8000);
            await loadSets();
          } else if (job.status === "failed") {
            stopPolling();
            const message = job.error ?? "TC 생성에 실패했습니다.";
            setGenerating(false);
            setShowGenerate(true);
            setGenError(message);
            pushToast("error", message);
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
    loadFolders();
    const activeJob = localStorage.getItem(JOB_STORAGE_KEY);
    if (activeJob) startPolling(activeJob);
    return () => {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const query = search.trim().toLowerCase();
  const folderById = new Map(folders.map((f) => [f.id, f]));

  // 하위 폴더 목록 (이름순은 API 정렬 유지)
  const childFolders = (parentId: string | null) => folders.filter((f) => f.parent_id === parentId);

  // "tf 200 / 프로젝트A" 형태의 전체 경로
  const folderPath = (id: string): string => {
    const parts: string[] = [];
    let cur: TcFolder | undefined = folderById.get(id);
    while (cur) {
      parts.unshift(cur.name);
      cur = cur.parent_id ? folderById.get(cur.parent_id) : undefined;
    }
    return parts.join(" / ");
  };

  // 현재 폴더까지의 브레드크럼 경로
  const breadcrumb: TcFolder[] = [];
  {
    let cur = currentFolder ? folderById.get(currentFolder) : undefined;
    while (cur) {
      breadcrumb.unshift(cur);
      cur = cur.parent_id ? folderById.get(cur.parent_id) : undefined;
    }
  }

  // 자기 자신 + 모든 하위 폴더 id (폴더 이동 대상에서 제외)
  const descendantIds = (id: string): Set<string> => {
    const result = new Set<string>([id]);
    const walk = (pid: string) => {
      for (const child of folders.filter((f) => f.parent_id === pid)) {
        result.add(child.id);
        walk(child.id);
      }
    };
    walk(id);
    return result;
  };

  // 하위 폴더 포함 세트 수
  const recursiveSetCount = (id: string): number => {
    const ids = descendantIds(id);
    return sets.filter((s) => s.folder_id && ids.has(s.folder_id)).length;
  };

  // 검색 중엔 전체에서 찾고, 아니면 현재 폴더의 세트만 보여준다 (Drive 방식)
  const visibleSets = query
    ? sets.filter((s) =>
        [s.name, s.filename, s.uploaded_by ?? ""].some((v) => v.toLowerCase().includes(query))
      )
    : sets.filter((s) => (s.folder_id ?? null) === currentFolder);
  const visibleFolders = query ? [] : childFolders(currentFolder);

  async function handleCreateFolder(e: React.FormEvent) {
    e.preventDefault();
    const name = newFolderName.trim();
    if (!name) return;
    try {
      const res = await fetch(`${API_BASE_URL}/testcases/folders`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, parent_id: currentFolder }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "폴더 생성에 실패했습니다.");
      }
      setNewFolderName("");
      setCreatingFolder(false);
      await loadFolders();
    } catch (err) {
      pushToast("error", err instanceof Error ? err.message : "폴더 생성 중 오류가 발생했습니다.");
    }
  }

  async function handleRenameFolder(folder: TcFolder) {
    const name = window.prompt("폴더 이름 변경", folder.name)?.trim();
    if (!name || name === folder.name) return;
    try {
      const res = await fetch(`${API_BASE_URL}/testcases/folders/${folder.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "폴더 이름 변경에 실패했습니다.");
      }
      await loadFolders();
    } catch (err) {
      pushToast("error", err instanceof Error ? err.message : "폴더 이름 변경 중 오류가 발생했습니다.");
    }
  }

  async function handleDeleteFolder(folder: TcFolder) {
    const subCount = descendantIds(folder.id).size - 1;
    const setCount = recursiveSetCount(folder.id);
    const ok = window.confirm(
      `'${folder.name}' 폴더를 삭제할까요?\n` +
        (subCount > 0 ? `하위 폴더 ${subCount}개도 함께 삭제되고, ` : "") +
        `안에 있던 세트(${setCount}건)는 최상위(미분류)로 이동합니다.`
    );
    if (!ok) return;
    try {
      const res = await fetch(`${API_BASE_URL}/testcases/folders/${folder.id}`, { method: "DELETE" });
      if (!res.ok && res.status !== 204) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "폴더 삭제에 실패했습니다.");
      }
      // 삭제된 폴더(또는 그 하위)를 보고 있었다면 상위로 이동
      if (currentFolder && descendantIds(folder.id).has(currentFolder)) {
        setCurrentFolder(folder.parent_id);
      }
      await Promise.all([loadFolders(), loadSets()]);
    } catch (err) {
      pushToast("error", err instanceof Error ? err.message : "폴더 삭제 중 오류가 발생했습니다.");
    }
  }

  async function handleMoveFolder(folder: TcFolder, newParentId: string | null) {
    try {
      const res = await fetch(`${API_BASE_URL}/testcases/folders/${folder.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ parent_id: newParentId }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "폴더 이동에 실패했습니다.");
      }
      await loadFolders();
    } catch (err) {
      pushToast("error", err instanceof Error ? err.message : "폴더 이동 중 오류가 발생했습니다.");
      throw err;
    }
  }

  async function handleMoveSet(setId: string, folderId: string | null) {
    try {
      const res = await fetch(`${API_BASE_URL}/testcases/sets/${setId}/folder`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ folder_id: folderId }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "폴더 이동에 실패했습니다.");
      }
      setSets((prev) => prev.map((s) => (s.id === setId ? { ...s, folder_id: folderId } : s)));
      await loadFolders();
    } catch (err) {
      pushToast("error", err instanceof Error ? err.message : "폴더 이동 중 오류가 발생했습니다.");
      throw err;
    }
  }

  function openMoveModal(target: MoveTarget) {
    setMoveTarget(target);
    setMoveDestination(target.kind === "folder" ? target.item.parent_id : target.item.folder_id);
  }

  function closeMoveModal() {
    if (moving) return;
    setMoveTarget(null);
    setMoveDestination(null);
  }

  async function confirmMove() {
    if (!moveTarget) return;
    setMoving(true);
    try {
      if (moveTarget.kind === "folder") {
        await handleMoveFolder(moveTarget.item, moveDestination);
      } else {
        await handleMoveSet(moveTarget.item.id, moveDestination);
      }
      setMoveTarget(null);
      setMoveDestination(null);
      pushToast("success", "폴더 위치를 이동했습니다.", 3000);
    } catch {
      // 각 이동 함수에서 오류 토스트를 표시하며, 모달은 다시 시도할 수 있도록 유지한다.
    } finally {
      setMoving(false);
    }
  }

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
          folder_id: currentFolder,
          requester_id: getRequesterId(),
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "TC 생성 요청에 실패했습니다.");
      }
      const job: GenerateJob = await res.json();
      pushToast("info", "TC 작성엔 시간이 걸릴 수 있어요. 완료되면 알려드릴게요.", 6000);
      startPolling(job.job_id);
    } catch (err) {
      const message = err instanceof Error ? err.message : "TC 생성 요청 중 오류가 발생했습니다.";
      setGenError(message);
      pushToast("error", message);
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

      {moveTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="move-modal-title"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) closeMoveModal();
          }}
        >
          <div className="w-full max-w-md rounded-lg border border-[var(--border)] bg-[var(--background)] p-6 shadow-xl">
            <h2 id="move-modal-title" className="text-lg font-semibold">
              폴더 위치 이동
            </h2>
            <p className="mt-1 text-sm text-[var(--muted)]">
              <span className="font-medium text-[var(--foreground)]">‘{moveTarget.item.name}’</span>의 이동 위치를 선택하세요.
            </p>

            <div className="mt-5 max-h-72 overflow-y-auto rounded-md border border-[var(--border)] p-2">
              <label className="flex cursor-pointer items-center gap-3 rounded-md px-3 py-2 hover:bg-[var(--surface)]">
                <input
                  type="radio"
                  name="move-destination"
                  checked={moveDestination === null}
                  onChange={() => setMoveDestination(null)}
                  disabled={moving}
                />
                <span>📁 내 테스트케이스 (최상위)</span>
              </label>
              {folders
                .filter(
                  (folder) =>
                    moveTarget.kind === "set" || !descendantIds(moveTarget.item.id).has(folder.id)
                )
                .map((folder) => (
                  <label
                    key={folder.id}
                    className="flex cursor-pointer items-center gap-3 rounded-md px-3 py-2 hover:bg-[var(--surface)]"
                  >
                    <input
                      type="radio"
                      name="move-destination"
                      checked={moveDestination === folder.id}
                      onChange={() => setMoveDestination(folder.id)}
                      disabled={moving}
                    />
                    <span className="min-w-0 truncate">📁 {folderPath(folder.id)}</span>
                  </label>
                ))}
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={closeMoveModal}
                disabled={moving}
                className="rounded-md border border-[var(--border)] px-4 py-2 text-sm hover:bg-[var(--surface)] disabled:opacity-60"
              >
                취소
              </button>
              <button
                type="button"
                onClick={confirmMove}
                disabled={
                  moving ||
                  moveDestination ===
                    (moveTarget.kind === "folder" ? moveTarget.item.parent_id : moveTarget.item.folder_id)
                }
                className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
              >
                {moving ? "이동 중..." : "이동"}
              </button>
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="mb-4 rounded-md border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {!loading && (
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <nav className="flex flex-wrap items-center gap-1 text-sm" aria-label="폴더 경로">
            <button
              onClick={() => setCurrentFolder(null)}
              className={`rounded-md px-2 py-1 ${
                currentFolder === null
                  ? "font-semibold"
                  : "text-[var(--muted)] hover:bg-[var(--surface)] hover:text-inherit"
              }`}
            >
              내 테스트케이스
            </button>
            {breadcrumb.map((f, i) => (
              <span key={f.id} className="flex items-center gap-1">
                <span className="text-[var(--muted)]">›</span>
                <button
                  onClick={() => setCurrentFolder(f.id)}
                  className={`rounded-md px-2 py-1 ${
                    i === breadcrumb.length - 1
                      ? "font-semibold"
                      : "text-[var(--muted)] hover:bg-[var(--surface)] hover:text-inherit"
                  }`}
                >
                  {f.name}
                </button>
              </span>
            ))}
          </nav>
          <span className="flex-1" />
          {creatingFolder ? (
            <form onSubmit={handleCreateFolder} className="inline-flex items-center gap-1">
              <input
                autoFocus
                value={newFolderName}
                onChange={(e) => setNewFolderName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Escape") {
                    setCreatingFolder(false);
                    setNewFolderName("");
                  }
                }}
                placeholder="폴더 이름"
                className="w-36 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1 text-sm"
              />
              <button type="submit" className="rounded-full bg-blue-600 px-3 py-1 text-sm text-white hover:bg-blue-700">
                추가
              </button>
              <button
                type="button"
                onClick={() => {
                  setCreatingFolder(false);
                  setNewFolderName("");
                }}
                className="rounded-full border border-[var(--border)] px-3 py-1 text-sm hover:bg-[var(--surface)]"
              >
                취소
              </button>
            </form>
          ) : (
            <button
              onClick={() => setCreatingFolder(true)}
              className="rounded-full border border-dashed border-[var(--border)] px-3 py-1 text-sm text-[var(--muted)] hover:bg-[var(--surface)]"
            >
              ＋ 새 폴더
            </button>
          )}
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
      ) : sets.length === 0 && folders.length === 0 ? (
        <p className="text-[var(--muted)]">
          업로드된 테스트케이스가 없습니다. tc-writer 스킬로 생성한 CSV를 업로드해주세요.
        </p>
      ) : visibleFolders.length === 0 && visibleSets.length === 0 ? (
        <p className="text-[var(--muted)]">
          {query ? `"${search}" 검색 결과가 없습니다.` : "이 폴더는 비어 있습니다."}
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
          <table className="w-full text-sm">
            <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
              <tr>
                <th className="px-4 py-2 font-medium">이름</th>
                <th className="px-4 py-2 font-medium">TC 수</th>
                <th className="px-4 py-2 font-medium">Figma</th>
                <th className="px-4 py-2 font-medium">업로드자</th>
                <th className="px-4 py-2 font-medium">업로드일</th>
              </tr>
            </thead>
            <tbody>
              {visibleFolders.map((f) => (
                <tr key={f.id} className="group border-t border-[var(--border)] hover:bg-[var(--surface)]">
                  <td className="px-4 py-2">
                    <button
                      onClick={() => setCurrentFolder(f.id)}
                      className="font-medium hover:underline"
                    >
                      📁 {f.name}
                    </button>
                    <span className="ml-2 hidden gap-1 text-xs group-hover:inline-flex">
                      <button
                        onClick={() => handleRenameFolder(f)}
                        className="rounded px-1 opacity-60 hover:opacity-100"
                        title="이름 변경"
                        aria-label={`${f.name} 폴더 이름 변경`}
                      >
                        ✎
                      </button>
                      <button
                        onClick={() => handleDeleteFolder(f)}
                        className="rounded px-1 opacity-60 hover:opacity-100"
                        title="폴더 삭제"
                        aria-label={`${f.name} 폴더 삭제`}
                      >
                        🗑
                      </button>
                    </span>
                  </td>
                  <td className="px-4 py-2">{recursiveSetCount(f.id)}</td>
                  <td className="px-4 py-2 text-[var(--muted)]">-</td>
                  <td className="px-4 py-2 text-[var(--muted)]">-</td>
                  <td className="px-4 py-2 text-[var(--muted)]">
                    <div className="flex items-center justify-between gap-3">
                      <span>{new Date(f.created_at).toLocaleString("ko-KR")}</span>
                      <button
                        type="button"
                        onClick={() => openMoveModal({ kind: "folder", item: f })}
                        className="shrink-0 rounded-md border border-[var(--border)] px-2.5 py-1 text-xs text-[var(--foreground)] hover:bg-[var(--surface)]"
                      >
                        이동
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {visibleSets.map((s) => (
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
                    <div className="flex items-center justify-between gap-3">
                      <span>{new Date(s.created_at).toLocaleString("ko-KR")}</span>
                      <button
                        type="button"
                        onClick={() => openMoveModal({ kind: "set", item: s })}
                        className="shrink-0 rounded-md border border-[var(--border)] px-2.5 py-1 text-xs text-[var(--foreground)] hover:bg-[var(--surface)]"
                      >
                        이동
                      </button>
                    </div>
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
