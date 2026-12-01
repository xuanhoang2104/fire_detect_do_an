/** Fetch wrapper for the FastAPI backend: JSON in/out, FastAPI `detail` errors -> ApiError. */
export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function api<T>(
  path: string,
  init: { method?: "GET" | "POST"; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method: init.method ?? (init.body === undefined ? "GET" : "POST"),
      headers: init.body === undefined ? undefined : { "Content-Type": "application/json" },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      signal: init.signal,
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError("Không kết nối được máy chủ", 0);
  }
  const data = await res.json().catch((e: unknown) => {
    if ((e as Error)?.name === "AbortError") throw e;
    return null;
  });
  if (!res.ok) {
    const d = data?.detail;
    const msg = Array.isArray(d)
      ? d.map((x: { msg: string }) => x.msg).join("; ")
      : typeof d === "string"
        ? d
        : `Lỗi ${res.status}`;
    throw new ApiError(msg, res.status);
  }
  return data as T;
}
