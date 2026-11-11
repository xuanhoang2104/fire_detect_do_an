import { useCallback, useEffect, useRef, useState } from "react";

const KEY = "fw.sound";
const TONES = [880, 660] as const;
const STEP_MS = 400;

type AudioCtor = typeof AudioContext;
function audioCtor(): AudioCtor | undefined {
  const w = window as unknown as { AudioContext?: AudioCtor; webkitAudioContext?: AudioCtor };
  return w.AudioContext ?? w.webkitAudioContext;
}

function wished(): boolean {
  try {
    return localStorage.getItem(KEY) === "1";
  } catch {
    return false;
  }
}

function remember(on: boolean) {
  try {
    localStorage.setItem(KEY, on ? "1" : "0");
  } catch {
    // not persisted; the choice still applies until the page closes
  }
}

/**
 * Danger alarm: a two-tone beep (880/660 Hz, 0.4 s each) looping while `active` and `enabled`.
 * Browsers only allow audio after a user gesture, so `enable()` must run inside a click handler.
 * localStorage["fw.sound"] remembers the wish only: when it is "1" the first click anywhere enables sound.
 */
export function useAlarm(active: boolean): { enabled: boolean; enable(): void; mute(): void } {
  const [enabled, setEnabled] = useState(false);
  const ctxRef = useRef<AudioContext | null>(null);

  const enable = useCallback(() => {
    const Ctor = audioCtor();
    if (Ctor) {
      try {
        ctxRef.current ??= new Ctor();
        void ctxRef.current.resume().catch(() => {});
      } catch {
        // audio unavailable (policy, no device): the visual alarm still works
      }
    }
    setEnabled(true);
    remember(true);
  }, []);

  const mute = useCallback(() => {
    setEnabled(false);
    remember(false);
  }, []);

  useEffect(() => {
    if (enabled || !wished()) return;
    const onClick = () => enable();
    document.addEventListener("click", onClick, { once: true });
    return () => document.removeEventListener("click", onClick);
  }, [enabled, enable]);

  useEffect(() => {
    const ctx = ctxRef.current;
    if (!active || !enabled || !ctx) return;
    const gain = ctx.createGain();
    gain.gain.value = 0.12;
    gain.connect(ctx.destination);
    const osc = ctx.createOscillator();
    osc.type = "square";
    osc.frequency.value = TONES[0];
    osc.connect(gain);
    osc.start();
    let step = 0;
    const timer = setInterval(() => {
      step += 1;
      osc.frequency.setValueAtTime(TONES[step % 2], ctx.currentTime);
    }, STEP_MS);
    return () => {
      clearInterval(timer);
      try {
        osc.stop();
      } catch {
        // already stopped
      }
      osc.disconnect();
      gain.disconnect();
    };
  }, [active, enabled]);

  useEffect(
    () => () => {
      void ctxRef.current?.close().catch(() => {});
      ctxRef.current = null;
    },
    [],
  );

  return { enabled, enable, mute };
}
