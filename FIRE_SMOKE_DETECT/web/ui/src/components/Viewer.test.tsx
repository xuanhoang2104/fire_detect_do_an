import { act, fireEvent, render, screen } from "@testing-library/react";
import { Viewer } from "./Viewer";

describe("Viewer", () => {
  afterEach(() => vi.useRealTimers());

  it("on image error shows 'Mất hình' and reloads with a cache-buster after 2 s", () => {
    vi.useFakeTimers();
    render(<Viewer src="/api/stream.mjpg" label="Hình camera" />);
    const img = screen.getByRole("img", { name: "Hình camera" });
    expect(img).toHaveAttribute("src", "/api/stream.mjpg");
    expect(screen.queryByText(/Mất hình/)).toBeNull();

    fireEvent.error(img);
    expect(screen.getByText("Mất hình — đang thử lại")).toBeInTheDocument();

    act(() => vi.advanceTimersByTime(1999));
    expect(img).toHaveAttribute("src", "/api/stream.mjpg");
    act(() => vi.advanceTimersByTime(1));
    expect(img).toHaveAttribute("src", "/api/stream.mjpg?r=1");

    fireEvent.load(img);
    expect(screen.queryByText(/Mất hình/)).toBeNull();
  });

  it("one retry per error: a pending request is never replaced; back-off 2 → 4 → 8 → 10 s, reset on load", () => {
    vi.useFakeTimers();
    render(<Viewer src="/api/stream.mjpg" label="Hình camera" />);
    const img = screen.getByRole("img", { name: "Hình camera" });
    const fail = (expectR: number, delay: number) => {
      fireEvent.error(img);
      act(() => vi.advanceTimersByTime(delay - 1));
      expect(img).toHaveAttribute("src", expectR === 1 ? "/api/stream.mjpg" : `/api/stream.mjpg?r=${expectR - 1}`);
      act(() => vi.advanceTimersByTime(1));
      expect(img).toHaveAttribute("src", `/api/stream.mjpg?r=${expectR}`);
    };
    fail(1, 2000);
    // Slow first frame (v2 model loading): no error, no load -> the pending request is left alone.
    act(() => vi.advanceTimersByTime(60000));
    expect(img).toHaveAttribute("src", "/api/stream.mjpg?r=1");
    fail(2, 4000);
    fail(3, 8000);
    fail(4, 10000);
    fail(5, 10000);
    // A second error while a retry is already scheduled does not schedule another.
    fireEvent.error(img);
    fireEvent.error(img);
    act(() => vi.advanceTimersByTime(10000));
    expect(img).toHaveAttribute("src", "/api/stream.mjpg?r=6");
    act(() => vi.advanceTimersByTime(30000));
    expect(img).toHaveAttribute("src", "/api/stream.mjpg?r=6");
    // A loaded frame resets the back-off to 2 s.
    fireEvent.load(img);
    fail(7, 2000);
  });

  it("appends the cache-buster with & when the src already has a query", () => {
    vi.useFakeTimers();
    render(<Viewer src="/api/record/stream.mjpg?t=5" label="Xem trước" />);
    const img = screen.getByRole("img", { name: "Xem trước" });
    fireEvent.error(img);
    act(() => vi.advanceTimersByTime(2000));
    expect(img).toHaveAttribute("src", "/api/record/stream.mjpg?t=5&r=1");
  });

  it("src null: empty state, no image", () => {
    render(<Viewer src={null} label="Hình camera" />);
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getByText("Chưa có hình")).toBeInTheDocument();
  });

  it("renders the overlay over the image", () => {
    render(<Viewer src="/api/stream.mjpg" label="Hình camera" overlay={<span>192.168.1.64</span>} />);
    expect(screen.getByText("192.168.1.64")).toBeInTheDocument();
  });
});
