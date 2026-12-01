import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SCENARIOS } from "../../mock/fixtures";
import { TvView } from "./TvView";

describe("TvView", () => {
  it("displays live camera stream, big level banner and clock", () => {
    render(<TvView statusResp={SCENARIOS.danger} offline={false} refreshStatus={vi.fn()} />);
    expect(screen.getByText("Nguy hiểm")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Thoát trình chiếu" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Trình chiếu camera/ })).toBeInTheDocument();
  });

  it("offers return button when no live session is running", () => {
    render(<TvView statusResp={SCENARIOS.idle} offline={false} refreshStatus={vi.fn()} />);
    expect(screen.getByText("Không có phiên giám sát nào đang chạy")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Quay lại Giám sát" })).toHaveAttribute("href", "#/live");
  });

  it("clicking Thoát navigates back to #/live", () => {
    render(<TvView statusResp={SCENARIOS.danger} offline={false} refreshStatus={vi.fn()} />);
    const exitBtn = screen.getByRole("button", { name: "Thoát trình chiếu" });
    fireEvent.click(exitBtn);
    expect(location.hash).toBe("#/live");
  });
});
