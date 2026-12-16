import { useEffect, useState } from "react";

import { formatNumber } from "../lib/format";

interface CountUpProps {
  value: number;
  /** When true, count up from 0. When false, show `value` immediately. */
  animate?: boolean;
  /** Delay before counting starts (ms). Matches the boot timeline. */
  delay?: number;
  /** Total count duration (ms). */
  duration?: number;
}

/**
 * Renders a number that optionally counts up from 0 with an ease-out curve.
 * Uses `requestAnimationFrame` — no timers leak if the component unmounts.
 */
export function CountUp({
  value,
  animate = false,
  delay = 0,
  duration = 700,
}: CountUpProps) {
  const [display, setDisplay] = useState<number>(animate ? 0 : value);

  useEffect(() => {
    if (!animate) {
      setDisplay(value);
      return;
    }

    // Respect reduced motion by snapping to the final value
    let reduced = false;
    try {
      reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch {
      /* ignore */
    }
    if (reduced) {
      setDisplay(value);
      return;
    }

    let frame = 0;
    let start: number | null = null;

    const timer = window.setTimeout(() => {
      const step = (timestamp: number) => {
        if (start === null) start = timestamp;
        const elapsed = timestamp - start;
        const progress = Math.min(elapsed / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
        setDisplay(Math.round(eased * value));
        if (progress < 1) {
          frame = requestAnimationFrame(step);
        }
      };
      frame = requestAnimationFrame(step);
    }, delay);

    return () => {
      window.clearTimeout(timer);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [animate, delay, duration, value]);

  return <>{formatNumber(display)}</>;
}