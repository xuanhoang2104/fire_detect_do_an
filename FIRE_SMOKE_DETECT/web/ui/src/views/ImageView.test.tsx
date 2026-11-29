import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { imageTestResult, models } from "../../mock/fixtures";
import { api, ApiError } from "../api/client";
import type { ImageTestRequest } from "../api/types";
import { ImageView, verdict } from "./ImageView";

vi.mock("../api/client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("../api/client")>();
  return { ...mod, api: vi.fn() };
});
const apiMock = vi.mocked(api);

const props = { statusResp: null, offline: false, refreshStatus: () => {} };
const png = (name = "bep.png", type = "image/png") => new File([new Uint8Array([137, 80, 78, 71])], name, { type });

function pick(file: File) {
  const input = document.querySelector('input[type="file"]') as HTMLInputElement;
  fireEvent.change(input, { target: { files: [file] } });
}

describe("verdict", () => {
  it("names what was found", () => {
    expect(verdict({ fire: 2, smoke: 0 })).toBe("Phát hiện lửa");
    expect(verdict({ fire: 0, smoke: 1 })).toBe("Phát hiện khói");
    expect(verdict({ fire: 1, smoke: 1 })).toBe("Phát hiện lửa và khói");
    expect(verdict({ fire: 0, smoke: 0 })).toBe("Không phát hiện lửa hay khói");
  });
});

describe("ImageView", () => {
  beforeEach(() => {
    apiMock.mockReset();
    apiMock.mockImplementation(async (path: string) => (path === "/api/models" ? models : imageTestResult) as never);
  });

  it("asks for an image before testing", async () => {
    render(<ImageView {...props} />);
    fireEvent.click(screen.getByRole("button", { name: "Kiểm tra ảnh" }));
    expect(await screen.findByText("Chọn một ảnh trước.")).toBeInTheDocument();
    expect(apiMock).not.toHaveBeenCalledWith("/api/image/test", expect.anything());
  });

  it("rejects a file that is not a supported image", async () => {
    render(<ImageView {...props} />);
    pick(png("video.mp4", "video/mp4"));
    expect(await screen.findByText("Chỉ nhận ảnh JPG, PNG hoặc WEBP.")).toBeInTheDocument();
  });

  it("sends the picked image with the chosen model and shows the boxes", async () => {
    render(<ImageView {...props} />);
    pick(png());
    expect(await screen.findByText("Đã chọn: bep.png")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Model")).toHaveValue(models.recommended));

    fireEvent.click(screen.getByRole("button", { name: "Kiểm tra ảnh" }));
    expect(await screen.findByRole("heading", { name: "Phát hiện lửa và khói" })).toBeInTheDocument();

    const call = apiMock.mock.calls.find(([p]) => p === "/api/image/test");
    const body = call?.[1]?.body as ImageTestRequest;
    expect(body.image_b64).toMatch(/^data:image\/png;base64,/);
    expect(body).toMatchObject({ model: models.recommended, conf: 0.25, engine: "" });

    expect(screen.getByRole("heading", { name: "Các vùng phát hiện (3)" })).toBeInTheDocument();
    expect(screen.getByText("86%")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /với khung phát hiện/ })).toHaveAttribute("src", imageTestResult.annotated_url);

    fireEvent.click(screen.getByRole("button", { name: "Ảnh gốc" }));
    expect(screen.getByRole("img", { name: "Ảnh bep.png" }).getAttribute("src")).toMatch(/^data:image\/png/);
  });

  it("says so when nothing is found", async () => {
    apiMock.mockImplementation(async (path: string) =>
      (path === "/api/models" ? models : { ...imageTestResult, counts: { fire: 0, smoke: 0 }, detections: [] }) as never);
    render(<ImageView {...props} />);
    pick(png());
    await screen.findByText("Đã chọn: bep.png");
    fireEvent.click(screen.getByRole("button", { name: "Kiểm tra ảnh" }));
    expect(await screen.findByRole("heading", { name: "Không phát hiện lửa hay khói" })).toBeInTheDocument();
    expect(screen.getByText(/không tìm thấy vùng lửa hay khói nào/)).toBeInTheDocument();
  });

  it("shows the server's error message", async () => {
    apiMock.mockImplementation(async (path: string) => {
      if (path === "/api/models") return models as never;
      throw new ApiError("Khong doc duoc anh (chi nhan JPG, PNG, WEBP)", 400);
    });
    render(<ImageView {...props} />);
    pick(png());
    await screen.findByText("Đã chọn: bep.png");
    fireEvent.click(screen.getByRole("button", { name: "Kiểm tra ảnh" }));
    expect(await screen.findByText("Khong doc duoc anh (chi nhan JPG, PNG, WEBP)")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Kiểm tra ảnh" })).toBeEnabled();
  });

  it("disables the test button while offline", () => {
    render(<ImageView {...props} offline />);
    expect(screen.getByRole("button", { name: "Kiểm tra ảnh" })).toBeDisabled();
  });
});
