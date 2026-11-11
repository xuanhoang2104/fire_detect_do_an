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

  it("latched while the camera sees nothing: explains the latch", () => {
    render(<AlertBanner status={SCENARIOS.danger_latched.status} offline={false} onAck={noop} acking={false} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Đã chốt — chờ người xác nhận an toàn");
  });

  it("suspicious is an alert and shows the reason", () => {
    render(<AlertBanner status={SCENARIOS.suspicious.status} offline={false} onAck={noop} acking={false} />);
    const banner = screen.getByRole("alert");
    expect(banner).toHaveTextContent("Nghi ngờ");
    expect(banner).toHaveTextContent("Khói nhẹ 3/5 khung");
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
