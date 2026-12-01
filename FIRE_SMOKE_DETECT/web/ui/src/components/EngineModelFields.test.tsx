import { fireEvent, render, screen } from "@testing-library/react";
import { models } from "../../mock/fixtures";
import type { ModelsResponse } from "../api/types";
import { EngineModelFields, type EngineModelValue } from "./EngineModelFields";

const FW: EngineModelValue = { engine: "", model: "yolo11n_fire_v3", conf: 0.25 };

describe("EngineModelFields", () => {
  it("FireWatch: model select with info box and a 0.10–0.60 / 0.05 slider", () => {
    render(<EngineModelFields idPrefix="video" models={models} value={FW} onChange={vi.fn()} />);
    expect(screen.getByLabelText("Model")).toHaveValue("yolo11n_fire_v3");
    expect(screen.getByText("Đề xuất")).toBeInTheDocument();
    expect(screen.getByText("5.4 MB")).toBeInTheDocument();
    expect(screen.getByText("Cân bằng tốc độ/độ chính xác trên CPU")).toBeInTheDocument();
    const slider = screen.getByRole("slider");
    expect(slider).toHaveAttribute("id", "video-conf");
    expect(slider).toHaveAttribute("min", "0.1");
    expect(slider).toHaveAttribute("max", "0.6");
    expect(slider).toHaveAttribute("step", "0.05");
    expect(screen.getByText("0.25")).toBeInTheDocument();
  });

  it("switching to v2 resets conf to the engine default and hides the model select", () => {
    const onChange = vi.fn();
    const { rerender } = render(<EngineModelFields idPrefix="live" models={models} value={FW} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Hệ thống phát hiện"), { target: { value: "v2" } });
    expect(onChange).toHaveBeenCalledWith({ engine: "v2", model: "yolo11n_fire_v3", conf: 0.03 });

    rerender(<EngineModelFields idPrefix="live" models={models} value={{ ...FW, engine: "v2", conf: 0.03 }} onChange={onChange} />);
    expect(screen.queryByLabelText("Model")).toBeNull();
    const slider = screen.getByRole("slider");
    expect(slider).toHaveAttribute("min", "0.01");
    expect(slider).toHaveAttribute("max", "0.3");
    expect(slider).toHaveAttribute("step", "0.01");
  });

  it("v2 default conf falls back to 0.03; back to FireWatch resets to 0.25", () => {
    const noDefault: ModelsResponse = {
      ...models, engines: models.engines.map((e) => (e.id === "v2" ? { ...e, default_conf: undefined } : e)),
    };
    const onChange = vi.fn();
    const { rerender } = render(<EngineModelFields idPrefix="x" models={noDefault} value={FW} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Hệ thống phát hiện"), { target: { value: "v2" } });
    expect(onChange).toHaveBeenLastCalledWith({ ...FW, engine: "v2", conf: 0.03 });
    rerender(<EngineModelFields idPrefix="x" models={noDefault} value={{ ...FW, engine: "v2", conf: 0.12 }} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Hệ thống phát hiện"), { target: { value: "" } });
    expect(onChange).toHaveBeenLastCalledWith({ ...FW, engine: "", conf: 0.25 });
  });

  it("an unavailable v2 engine is a disabled option", () => {
    const off: ModelsResponse = { ...models, engines: models.engines.map((e) => ({ ...e, available: e.id !== "v2" })) };
    render(<EngineModelFields idPrefix="x" models={off} value={FW} onChange={vi.fn()} />);
    expect(screen.getByRole("option", { name: /chưa có gói/ })).toBeDisabled();
  });

  it("picks the recommended model when none is chosen yet", () => {
    const onChange = vi.fn();
    render(<EngineModelFields idPrefix="x" models={models} value={{ ...FW, model: "" }} onChange={onChange} />);
    expect(onChange).toHaveBeenCalledWith({ ...FW, model: "yolo11n_fire_v3" });
  });

  it("a model without metrics says so", () => {
    render(<EngineModelFields idPrefix="x" models={models} value={{ ...FW, model: "yolov8n_baseline" }} onChange={vi.fn()} />);
    expect(screen.getByText(/Chưa có số đo/)).toBeInTheDocument();
  });
});
