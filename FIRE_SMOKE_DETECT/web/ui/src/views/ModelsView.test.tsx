import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { models } from "../../mock/fixtures";
import { api, ApiError } from "../api/client";
import { ModelsView } from "./ModelsView";

vi.mock("../api/client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("../api/client")>();
  return { ...mod, api: vi.fn() };
});
const apiMock = vi.mocked(api);

describe("ModelsView", () => {
  beforeEach(() => {
    apiMock.mockReset();
    apiMock.mockResolvedValue(models);
  });

  it("displays model cards with recommended model first and recall bars with aria-label", async () => {
    render(<ModelsView />);
    expect(await screen.findByText(models.recommended)).toBeInTheDocument();
    expect(screen.getByText("Đề xuất")).toBeInTheDocument();
    expect(screen.getByText(/Cân bằng tốc độ\/độ chính xác trên CPU/)).toBeInTheDocument();

    const fireBars = screen.getAllByRole("img", { name: /Recall lửa/ });
    expect(fireBars.length).toBeGreaterThan(0);
    expect(fireBars[0]).toHaveAttribute("aria-label");
  });

  it("loading state shows skeleton placeholders", () => {
    apiMock.mockImplementation(() => new Promise(() => {}));
    render(<ModelsView />);
    expect(screen.getAllByText("Đang tải…").length).toBeGreaterThan(0);
  });

  it("error state displays error message and retries", async () => {
    apiMock.mockRejectedValue(new ApiError("Lỗi kết nối máy chủ", 500));
    render(<ModelsView />);
    expect(await screen.findByText("Không tải được dữ liệu")).toBeInTheDocument();

    apiMock.mockResolvedValue(models);
    fireEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByText(models.recommended)).toBeInTheDocument();
  });

  it("empty state when no models are returned", async () => {
    apiMock.mockResolvedValue({ models: [], recommended: "", reason: "", engines: [] });
    render(<ModelsView />);
    expect(await screen.findByText("Chưa có mô hình")).toBeInTheDocument();
  });
});
