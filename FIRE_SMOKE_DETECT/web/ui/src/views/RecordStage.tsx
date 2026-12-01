import { CircleStop, FolderOpen } from "lucide-react";
import type { RecordResponse, RecordStatus } from "../api/types";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { Readout } from "../components/Readout";
import { Skeleton } from "../components/Skeleton";
import { CARD, OVERLAY_CHIP as CHIP, SECTION_TITLE } from "../components/ui";
import { Viewer } from "../components/Viewer";
import { fmtDateTime, fmtNum, fmtT } from "../format";

/** Recording is a state, not an alarm: brand dot + text, never the Nguy hiểm red. */
function RecState({ recording }: { recording: boolean }) {
  return recording ? (
    <span className="inline-flex items-center gap-2">
      <span aria-hidden="true" className="size-2 rounded-full bg-brand-strong" />
      Đang quay
    </span>
  ) : (
    <span className="inline-flex items-center gap-2">
      <CircleStop size={16} aria-hidden="true" className="text-muted" />
      Đã dừng
    </span>
  );
}

/** Preview of the camera while recording (`?t=` = that recording's start) in one card; the recorder's figures at its foot. */
export function RecordPreview({ st, className = "" }: { st: RecordStatus | null; className?: string }) {
  const live = !!st?.recording && st.started_at != null;
  return (
    <div className={`${CARD} flex flex-col p-2 ${className}`}>
      <Viewer
        src={live ? `/api/record/stream.mjpg?t=${st.started_at}` : null}
        label="Hình camera đang quay"
        emptyHint="Nhập IP, tên cảnh rồi bấm “Bắt đầu quay”. Hình xem trước hiện ở đây."
        overlay={
          live ? (
            <>
              <span className={CHIP}>
                <span aria-hidden="true" className="size-2 rounded-full bg-brand" />
                Đang quay
              </span>
              <span className={`${CHIP} tnum`}>{fmtT(st.elapsed)}</span>
            </>
          ) : undefined
        }
        frameClass="rounded-xl"
      />
      {st?.file && (
        <section
          aria-label="Số liệu quay"
          className="grid grid-cols-2 gap-x-4 gap-y-3 px-3 pt-3 pb-2 sm:grid-cols-[auto_minmax(0,2fr)_repeat(3,auto)] sm:gap-x-6"
        >
          <Readout label="Trạng thái" value={<RecState recording={st.recording} />} />
          <div className="col-span-2 min-w-0 sm:col-span-1">
            <Readout label="File" value={<span className="font-mono text-sm break-all">{st.file}</span>} />
          </div>
          <Readout label="Đã quay" value={`${fmtT(st.elapsed)}${st.seconds ? ` / ${fmtT(st.seconds)}` : ""}`} />
          <Readout label="Khung" value={st.frames ?? 0} />
          <Readout label="Tốc độ" value={`${fmtNum(st.fps)} fps`} />
        </section>
      )}
    </div>
  );
}

interface FilesProps {
  data: RecordResponse | null;
  error: string | null;
  onRetry: () => void;
  className?: string;
}

/** The mp4 files of the chosen folder (newest first, as the backend lists them). */
export function RecordFiles({ data, error, onRetry, className = "" }: FilesProps) {
  const folder = data?.folder ?? "";
  let body;
  if (error) body = <ErrorState message={error} onRetry={onRetry} />;
  else if (!data) body = <Skeleton rows={3} />;
  else if (!data.files.length) {
    body = <EmptyState icon={FolderOpen} title="Chưa có video nào" hint="Video quay xong sẽ nằm trong thư mục này." />;
  } else {
    body = (
      <div className="overflow-x-auto">
        <table aria-label={`Video trong thư mục ${folder}`} className="w-full text-sm">
          <thead>
            <tr className="border-b border-line text-left text-muted">
              <th scope="col" className="py-2 pr-3 font-medium whitespace-nowrap">Tên file</th>
              <th scope="col" className="px-3 py-2 text-right font-medium whitespace-nowrap">Dung lượng</th>
              <th scope="col" className="py-2 pl-3 font-medium whitespace-nowrap">Lúc quay</th>
            </tr>
          </thead>
          <tbody>
            {data.files.map((f) => (
              <tr key={f.name} className="border-b border-line last:border-b-0">
                <td className="py-2.5 pr-3 font-mono text-xs break-all text-ink">{f.name}</td>
                <td className="tnum px-3 py-2.5 text-right whitespace-nowrap">{`${f.size_mb} MB`}</td>
                <td className="tnum py-2.5 pl-3 whitespace-nowrap">{fmtDateTime(f.mtime)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  return (
    <section aria-labelledby="rec-files-h" className={`${CARD} p-4 md:p-6 ${className}`}>
      <h2 id="rec-files-h" className={`mb-3 ${SECTION_TITLE}`}>
        Video trong thư mục <span className="font-mono text-sm font-normal break-all text-muted">{folder}</span>
      </h2>
      {body}
    </section>
  );
}
