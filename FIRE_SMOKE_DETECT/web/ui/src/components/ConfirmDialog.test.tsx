import { fireEvent, render, screen } from "@testing-library/react";
import { ConfirmDialog } from "./ConfirmDialog";

describe("ConfirmDialog", () => {
  it("open: shows title and body; confirm and cancel call back", () => {
    const onConfirm = vi.fn();
    const onClose = vi.fn();
    render(
      <ConfirmDialog open title="Dừng giám sát?" confirmLabel="Dừng" tone="danger" onConfirm={onConfirm} onClose={onClose}>
        Phiên #42 sẽ dừng.
      </ConfirmDialog>,
    );
    const dialog = screen.getByRole("dialog", { name: "Dừng giám sát?" });
    expect(dialog).toHaveAttribute("open");
    expect(dialog).toHaveTextContent("Phiên #42 sẽ dừng.");
    fireEvent.click(screen.getByRole("button", { name: "Dừng" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Hủy" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("closed: not open", () => {
    render(<ConfirmDialog open={false} title="Dừng?" confirmLabel="Dừng" onConfirm={vi.fn()} onClose={vi.fn()} />);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("Esc (native cancel) closes through onClose", () => {
    const onClose = vi.fn();
    render(<ConfirmDialog open title="Dừng?" confirmLabel="Dừng" onConfirm={vi.fn()} onClose={onClose} />);
    fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("busy: confirm disabled and relabelled", () => {
    render(<ConfirmDialog open busy title="Dừng?" confirmLabel="Dừng" onConfirm={vi.fn()} onClose={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Đang gửi…" })).toBeDisabled();
  });
});
