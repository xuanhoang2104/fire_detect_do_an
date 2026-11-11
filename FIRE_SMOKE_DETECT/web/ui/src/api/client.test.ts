import { api, ApiError } from "./client";

function mockFetch(impl: () => Promise<Response>) {
  const fn = vi.fn(impl);
  vi.stubGlobal("fetch", fn);
  return fn;
}

const json = (status: number, body: unknown) =>
  Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));

const failure = (p: Promise<unknown>): Promise<ApiError> =>
  p.then(() => { throw new Error("expected rejection"); }, (e: ApiError) => e);

afterEach(() => vi.unstubAllGlobals());

describe("api", () => {
  it("returns parsed JSON on 200 and uses GET without body", async () => {
    const fetchFn = mockFetch(() => json(200, { a: 1 }));
    await expect(api<{ a: number }>("/api/x")).resolves.toEqual({ a: 1 });
    expect(fetchFn).toHaveBeenCalledWith("/api/x", expect.objectContaining({ method: "GET", body: undefined }));
  });

  it("POSTs JSON when a body is given", async () => {
    const fetchFn = mockFetch(() => json(200, { ok: true }));
    await api("/api/runs", { body: { kind: "video" } });
    expect(fetchFn).toHaveBeenCalledWith("/api/runs", expect.objectContaining({
      method: "POST", body: '{"kind":"video"}', headers: { "Content-Type": "application/json" },
    }));
  });

  it("throws ApiError with string detail and status on 409", async () => {
    mockFetch(() => json(409, { detail: "busy" }));
    const err = await failure(api("/api/runs", { method: "POST" }));
    expect(err).toBeInstanceOf(ApiError);
    expect(err.message).toBe("busy");
    expect(err.status).toBe(409);
  });

  it("joins validation messages on 422", async () => {
    mockFetch(() => json(422, { detail: [{ msg: "a" }, { msg: "b" }] }));
    const err = await failure(api("/api/runs", { body: {} }));
    expect(err).toBeInstanceOf(ApiError);
    expect(err.message).toBe("a; b");
    expect(err.status).toBe(422);
  });

  it("falls back to a generic message when the error body is not JSON", async () => {
    mockFetch(() => Promise.resolve(new Response("oops", { status: 500 })));
    const err = await failure(api("/api/x"));
    expect(err.status).toBe(500);
    expect(err.message).toBe("Lỗi 500");
  });

  it("maps network failure to ApiError status 0", async () => {
    mockFetch(() => Promise.reject(new TypeError("Failed to fetch")));
    const err = await failure(api("/api/x"));
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(0);
  });

  it("rethrows AbortError unchanged", async () => {
    mockFetch(() => Promise.reject(new DOMException("aborted", "AbortError")));
    const err = await failure(api("/api/x"));
    expect(err).not.toBeInstanceOf(ApiError);
    expect(err.name).toBe("AbortError");
  });

  it("rethrows AbortError raised while reading the body", async () => {
    const res = new Response("{}", { status: 200 });
    vi.spyOn(res, "json").mockRejectedValue(new DOMException("aborted", "AbortError"));
    mockFetch(() => Promise.resolve(res));
    const err = await failure(api("/api/x"));
    expect(err).not.toBeInstanceOf(ApiError);
    expect(err.name).toBe("AbortError");
  });
});
