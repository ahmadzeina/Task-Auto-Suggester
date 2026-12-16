import { useLayoutEffect, useRef, useState } from "react";

const SESSION_KEY = "tas-boot-played";
const BOOT_DURATION_MS = 3600;

function prefersReducedMotion(): boolean {
  if (typeof window === "undefined") return false;
  try {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  } catch {
    return false;
  }
}

function hasPlayedThisSession(): boolean {
  try {
    return sessionStorage.getItem(SESSION_KEY) === "1";
  } catch {
    return false;
  }
}

function markPlayed(): void {
  try {
    sessionStorage.setItem(SESSION_KEY, "1");
  } catch {
    /* ignore */
  }
}

/**
 * Plays the "Orchestrated Engine Boot" sequence once per browser session,
 * starting only when `active` is true (i.e. the user is signed in and the
 * workspace is about to render).
 *
 * - `useLayoutEffect` fires before first paint so `data-booting="true"` is
 *   present from the very first frame of the workspace — no flash of
 *   un-animated content.
 * - `startedRef` guards against StrictMode's double-invoke and against
 *   rapid `active` toggles.
 * - Respects `prefers-reduced-motion`.
 * - Fires at most once per session per tab.
 */
export function useBootSequence(active: boolean): { isBooting: boolean } {
  const [isBooting, setIsBooting] = useState(false);
  const startedRef = useRef(false);

  useLayoutEffect(() => {
    if (!active) {
      // If user logs out mid-boot, kill the animation immediately.
      setIsBooting(false);
      return;
    }
    if (startedRef.current) return;
    if (hasPlayedThisSession()) return;
    if (prefersReducedMotion()) return;

    startedRef.current = true;
    markPlayed();
    setIsBooting(true);
    window.setTimeout(() => setIsBooting(false), BOOT_DURATION_MS);
    // No cleanup — the boot must complete even if `active` toggles during the
    // 2s window. App.tsx never unmounts, so the timer cannot leak.
  }, [active]);

  return { isBooting };
}