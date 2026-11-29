import { useRef, useState, type ChangeEvent, type DragEvent, type FormEvent } from "react";
import { Cloud, Flame, ImageUp, Info, ScanSearch } from "lucide-react";
import { api } from "../api/client";
import type { ImageTestRequest, ImageTestResponse } from "../api/types";
import type { EngineModelValue } from "../components/EngineModelFields";
import { errorMsg, InlineMessage, type Msg } from "../components/InlineMessage";
import { PageHeader } from "../components/PageHeader";
import { BTN_PRIMARY_LG, CARD, FORM_BODY, FORM_CARD, FORM_FOOTER, SECTION_TITLE } from "../components/ui";
import { DetectionSection } from "./DetectionSection";
import type { ViewProps } from "./types";

const ACCEPT = ["image/jpeg", "image/png", "image/webp"];
const MAX_MB = 20; // same cap as MAX_IMAGE_BYTES in server/api.py

interface Picked {
  name: string;
  dataUrl: string;
}

/** "Phát hiện lửa" / "Phát hiện khói" / both / none, from the box counts. */
export function verdict({ fire, smoke }: ImageTestResponse["counts"]): string {
  if (fire && smoke) return "Phát hiện lửa và khói";
  if (fire) return "Phát hiện lửa";
  if (smoke) return "Phát hiện khói";
  return "Không phát hiện lửa hay khói";
}

function readAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result));
    r.onerror = () => reject(new Error("Không đọc được file ảnh"));
    r.readAsDataURL(file);
  });
}

/**
 * Kiểm tra ảnh: pick any still image, run it through the detector (YOLO only) and see the boxes it finds.
 * A single image has no motion or history, so there is no alert level here; that needs Kiểm thử video.
 */
export function ImageView({ offline }: ViewProps) {
  const [picked, setPicked] = useState<Picked | null>(null);
  const [form, setForm] = useState<EngineModelValue>({ engine: "", model: "", conf: 0.25 });
  const [result, setResult] = useState<ImageTestResponse | null>(null);
  const [showBoxes, setShowBoxes] = useState(true);
  const [testing, setTesting] = useState(false);
  const [msg, setMsg] = useState<Msg | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  // Only the latest request may set the result (a new image while one is in flight discards the old answer).
  const reqId = useRef(0);

  const pickFile = async (file: File | undefined) => {
    if (!file) return;
    if (!ACCEPT.includes(file.type)) {
      setMsg({ kind: "error", text: "Chỉ nhận ảnh JPG, PNG hoặc WEBP." });
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setMsg({ kind: "error", text: `Ảnh quá lớn (tối đa ${MAX_MB} MB).` });
      return;
    }
    try {
      const dataUrl = await readAsDataUrl(file);
      reqId.current += 1;
      setPicked({ name: file.name, dataUrl });
      setResult(null);
      setTesting(false);
      setShowBoxes(true);
      setMsg(null);
    } catch (e) {
      setMsg(errorMsg(e));
    }
  };

  const onInput = (e: ChangeEvent<HTMLInputElement>) => {
    void pickFile(e.target.files?.[0]);
    e.target.value = ""; // picking the same file again still fires onChange
  };
  const onDrop = (e: DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    setDragging(false);
    void pickFile(e.dataTransfer.files?.[0]);
  };

  const test = async (e: FormEvent) => {
    e.preventDefault();
    if (!picked) {
      setMsg({ kind: "error", text: "Chọn một ảnh trước." });
      inputRef.current?.focus();
      return;
    }
    const id = ++reqId.current;
    setTesting(true);
    setMsg(null);
    try {
      const body: ImageTestRequest = { image_b64: picked.dataUrl, model: form.model, conf: form.conf, engine: form.engine };
      const res = await api<ImageTestResponse>("/api/image/test", { method: "POST", body });
      if (id !== reqId.current) return;
      setResult(res);
      setShowBoxes(true);
    } catch (err) {
      if (id === reqId.current) setMsg(errorMsg(err));
    } finally {
      if (id === reqId.current) setTesting(false);
    }
  };

  const shown = result && showBoxes ? result.annotated_url : picked?.dataUrl;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Kiểm tra ảnh"
        description="Chọn một ảnh bất kỳ rồi chạy qua bộ phát hiện để xem các vùng lửa, khói mà mô hình tìm thấy."
      />
      <div className="grid gap-4 md:gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="flex min-w-0 flex-col gap-4 lg:self-start">
          <section aria-labelledby="image-stage-h" className={`${CARD} min-w-0 p-5 md:p-6`}>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 id="image-stage-h" className={SECTION_TITLE}>
                {result ? verdict(result.counts) : "Ảnh"}
              </h2>
              {result && (
                <div role="group" aria-label="Chế độ xem" className="inline-flex rounded-lg bg-sunken p-0.5 text-sm">
                  {[true, false].map((on) => (
                    <button
                      key={String(on)}
                      type="button"
                      aria-pressed={showBoxes === on}
                      onClick={() => setShowBoxes(on)}
                      className={`h-9 rounded-md px-3 font-medium transition-colors ${
                        showBoxes === on ? "bg-surface text-ink shadow-card" : "text-muted hover:text-ink"
                      }`}
                    >
                      {on ? "Có khung" : "Ảnh gốc"}
                    </button>
                  ))}
                </div>
              )}
            </div>
            {shown ? (
              <div className="flex justify-center overflow-hidden rounded-xl bg-sunken">
                <img
                  src={shown}
                  alt={result && showBoxes ? `Ảnh ${picked?.name ?? ""} với khung phát hiện` : `Ảnh ${picked?.name ?? ""}`}
                  className="max-h-[560px] w-auto max-w-full object-contain"
                />
              </div>
            ) : (
              <div className="flex min-h-64 flex-col items-center justify-center gap-2 rounded-xl bg-sunken p-6 text-center text-muted">
                <ImageUp size={32} aria-hidden="true" />
                <p className="text-sm">Chưa có ảnh. Chọn hoặc kéo thả một ảnh vào khung bên cạnh.</p>
              </div>
            )}
            {result && (
              <p className="tnum mt-3 text-sm text-muted">
                {result.model} · ngưỡng {result.conf.toFixed(2)} · {result.width}×{result.height} px · {result.latency_ms} ms
              </p>
            )}
          </section>

          {result && (
            <section aria-labelledby="image-boxes-h" className={`${CARD} min-w-0 p-5 md:p-6`}>
              <h2 id="image-boxes-h" className={`${SECTION_TITLE} mb-4`}>
                Các vùng phát hiện ({result.detections.length})
              </h2>
              {result.detections.length === 0 ? (
                <p className="text-sm text-muted">
                  Mô hình không tìm thấy vùng lửa hay khói nào có độ tin cậy từ {result.conf.toFixed(2)} trở lên.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-muted">
                      <tr className="border-b border-line">
                        <th scope="col" className="py-2 pr-3 text-left font-medium">#</th>
                        <th scope="col" className="py-2 pr-3 text-left font-medium">Loại</th>
                        <th scope="col" className="py-2 pr-3 text-right font-medium">Độ tin cậy</th>
                        <th scope="col" className="py-2 text-right font-medium">Diện tích / ảnh</th>
                      </tr>
                    </thead>
                    <tbody className="tnum text-ink">
                      {result.detections.map((d, i) => {
                        const Icon = d.cls_name === "fire" ? Flame : Cloud;
                        return (
                          <tr key={i} className="border-b border-line last:border-0">
                            <td className="py-2 pr-3 text-muted">{i + 1}</td>
                            <td className="py-2 pr-3">
                              <span className="inline-flex items-center gap-1.5">
                                <Icon size={16} aria-hidden="true" className="text-muted" />
                                {d.cls_name === "fire" ? "Lửa" : d.cls_name === "smoke" ? "Khói" : d.cls_name}
                              </span>
                            </td>
                            <td className="py-2 pr-3 text-right">{Math.round(d.confidence * 100)}%</td>
                            <td className="py-2 text-right">{(d.area_ratio * 100).toFixed(2)}%</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
        </div>

        <form
          onSubmit={test}
          noValidate
          autoComplete="off"
          aria-label="Cấu hình kiểm tra ảnh"
          className={`${FORM_CARD} lg:self-start`}
        >
          <div className={FORM_BODY}>
            <section aria-labelledby="image-src-h" className="flex flex-col gap-3">
              <h2 id="image-src-h" className={SECTION_TITLE}>Ảnh</h2>
              <label
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={onDrop}
                className={`flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed p-5 text-center transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-brand-strong ${
                  dragging ? "border-brand-strong bg-brand-soft" : "border-line hover:bg-sunken"
                }`}
              >
                <input
                  ref={inputRef}
                  type="file"
                  accept={ACCEPT.join(",")}
                  onChange={onInput}
                  className="sr-only"
                />
                <ImageUp size={24} aria-hidden="true" className="text-muted" />
                <span className="text-sm font-medium text-ink">
                  {picked ? "Chọn ảnh khác" : "Chọn ảnh hoặc kéo thả vào đây"}
                </span>
                <span className="text-xs text-muted">JPG, PNG, WEBP · tối đa {MAX_MB} MB</span>
              </label>
              {picked && <p className="truncate text-sm text-ink" title={picked.name}>Đã chọn: {picked.name}</p>}
            </section>
            <div className="border-t border-line pt-6">
              <DetectionSection idPrefix="image" value={form} onChange={setForm} disabled={testing} />
            </div>
            <p className="flex gap-1.5 text-xs text-muted">
              <Info size={14} aria-hidden="true" className="mt-px shrink-0" />
              Ảnh tĩnh chỉ kiểm tra tầng phát hiện (YOLO). Mức cảnh báo cần chuỗi khung hình nên chỉ có ở Kiểm thử
              video và Giám sát trực tiếp.
            </p>
          </div>
          <div className={FORM_FOOTER}>
            <InlineMessage msg={msg} />
            <button type="submit" disabled={testing || offline} className={`${BTN_PRIMARY_LG} w-full`}>
              <ScanSearch size={18} aria-hidden="true" />
              {testing ? "Đang kiểm tra…" : "Kiểm tra ảnh"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
