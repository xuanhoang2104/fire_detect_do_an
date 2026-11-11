import { useState } from "react";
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

  function Harness() {
    const [open, setOpen] = useState(false);
    return (
      <>
        <button type="button" onClick={() => setOpen(true)}>Dừng</button>
        <ConfirmDialog open={open} title="Dừng giám sát?" confirmLabel="Xác nhận" onConfirm={() => setOpen(false)} onClose={() => setOpen(false)} />
      </>
    );
  }
  const openFromTrigger = () => {
    const trigger = screen.getByRole("button", { name: "Dừng" });
    trigger.focus();
    fireEvent.click(trigger);
    expect(screen.getByRole("button", { name: "Hủy" })).toHaveFocus();
    return trigger;
  };

  it("focus returns to the trigger after Cancel", () => {
    render(<Harness />);
    const trigger = openFromTrigger();
    fireEvent.click(screen.getByRole("button", { name: "Hủy" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(trigger).toHaveFocus();
  });

  it("focus returns to the trigger after Esc and after Confirm", () => {
    render(<Harness />);
    let trigger = openFromTrigger();
    fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
    expect(trigger).toHaveFocus();
    trigger = openFromTrigger();
    fireEvent.click(screen.getByRole("button", { name: "Xác nhận" }));
    expect(trigger).toHaveFocus();
  });

  it("a native close after cancel does not call onClose twice", () => {
    const onClose = vi.fn();
    render(<ConfirmDialog open title="Dừng?" confirmLabel="Dừng" onConfirm={vi.fn()} onClose={onClose} />);
    const dialog = screen.getByRole("dialog");
    fireEvent(dialog, new Event("cancel", { cancelable: true }));
    fireEvent(dialog, new Event("close"));
    expect(onClose).toHaveBeenCalledTimes(1);
    fireEvent(dialog, new Event("close")); // browser-forced close without cancel
    expect(onClose).toHaveBeenCalledTimes(2);
  });
});
