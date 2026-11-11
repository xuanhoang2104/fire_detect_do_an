import { fireEvent, render, screen } from "@testing-library/react";
import { SCENARIOS } from "../../mock/fixtures";
import { AlertBanner } from "./AlertBanner";

const ACK = "Đã kiểm tra — an toàn";
const noop = () => {};

describe("AlertBanner", () => {
  it("danger + camera lost: shows both levels, the ack button and role=alert", () => {
    const onAck = vi.fn();
    render(<AlertBanner status={SCENARIOS.danger_camera_lost.status} offline={false} onAck={onAck} acking={false} />);
    const banner = screen.getByRole("alert");
    expect(banner).toHaveTextContent("Nguy hiểm");
    expect(banner).toHaveTextContent("Mất camera");
    expect(screen.queryByRole("status")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: ACK }));
    expect(onAck).toHaveBeenCalledTimes(1);
  });

  it("v2 danger that is not latched still offers ack", () => {
    render(<AlertBanner status={SCENARIOS.v2_danger_unlatched.status} offline={false} onAck={noop} acking={false} />);
    expect(screen.getByRole("button", { name: ACK })).toBeEnabled();
  });

  it("safe: no ack button, role=status", () => {
    render(<AlertBanner status={SCENARIOS.safe.status} offline={false} onAck={noop} acking={false} />);
    expect(screen.queryByRole("button", { name: ACK })).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent("An toàn");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("latched while the camera sees nothing: headline says latched, detail says for how long", () => {
    const { container } = render(
      <AlertBanner status={SCENARIOS.danger_latched.status} offline={false} onAck={noop} acking={false} />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent(/^Nguy hiểm \(đã chốt\)$/);
    expect(container).toHaveTextContent("Không còn thấy lửa/khói 00:35 — kiểm tra hiện trường rồi bấm xác nhận.");
  });

  it("danger latched + camera lost: 'Nguy hiểm (đã chốt)' and 'Mất camera' together", () => {
    render(<AlertBanner status={SCENARIOS.danger_camera_lost.status} offline={false} onAck={noop} acking={false} />);
    const live = screen.getByRole("alert");
    expect(live).toHaveTextContent("Nguy hiểm (đã chốt)");
    expect(live).toHaveTextContent("Mất camera");
    expect(screen.getByText("Chờ người kiểm tra hiện trường và xác nhận an toàn.")).toBeInTheDocument();
  });

  it("camera lost while latched: the worker's message first, then the latch note (as the old UI)", () => {
    const { container } = render(
      <AlertBanner status={SCENARIOS.danger_camera_lost.status} offline={false} onAck={noop} acking={false} />,
    );
    const lines = [...container.querySelectorAll("[data-detail]")].map((p) => p.textContent);
    expect(lines).toEqual(["Mất kết nối camera, đang thử lại", "Chờ người kiểm tra hiện trường và xác nhận an toàn."]);
    expect(container).not.toHaveTextContent("Lửa liên tục 2.1 s");
  });

  it("a worker message (connecting / reconnecting) wins over the reason", () => {
    const st = {
      ...SCENARIOS.suspicious.status!, state: "camera_lost", message: "Không tìm thấy camera — thử lại sau 10 giây",
    };
    const { container } = render(<AlertBanner status={st} offline={false} onAck={noop} acking={false} />);
    expect(container).toHaveTextContent("Không tìm thấy camera — thử lại sau 10 giây");
    expect(container).not.toHaveTextContent("Khói nhẹ 3/5 khung");
  });

  it("suspicious is an alert; the per-second reason stays outside the live region", () => {
    const { container } = render(
      <AlertBanner status={SCENARIOS.suspicious.status} offline={false} onAck={noop} acking={false} />,
    );
    const live = screen.getByRole("alert");
    expect(live).toHaveTextContent("Nghi ngờ");
    expect(live).not.toHaveTextContent("Khói nhẹ");
    expect(container).toHaveTextContent("Khói nhẹ 3/5 khung");
  });

  it("the live region does not change when only the reason changes", () => {
    const st = SCENARIOS.danger.status!;
    const { rerender } = render(<AlertBanner status={st} offline={false} onAck={noop} acking={false} />);
    const live = screen.getByRole("alert");
    const before = live.innerHTML;
    rerender(<AlertBanner status={{ ...st, reason: "Lửa liên tục 3.4 s" }} offline={false} onAck={noop} acking={false} />);
    expect(screen.getByRole("alert")).toBe(live);
    expect(live.innerHTML).toBe(before);
    expect(screen.getByText("Lửa liên tục 3.4 s")).toBeInTheDocument();
  });

  it("disables ack while the request is in flight", () => {
    render(<AlertBanner status={SCENARIOS.danger.status} offline={false} onAck={noop} acking />);
    expect(screen.getByRole("button", { name: /Đang gửi/ })).toBeDisabled();
  });

  it("offline without status shows only the offline state", () => {
    render(<AlertBanner status={null} offline onAck={noop} acking={false} />);
    expect(screen.getByRole("status")).toHaveTextContent("Mất kết nối máy chủ");
  });

  it("renders nothing without status while online", () => {
    const { container } = render(<AlertBanner status={null} offline={false} onAck={noop} acking={false} />);
    expect(container).toBeEmptyDOMElement();
  });
});
