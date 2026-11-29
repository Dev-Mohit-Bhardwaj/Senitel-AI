import React, { useEffect, useState } from "react";

interface AnimatedCounterProps {
  value: number;
  suffix?: string;
  decimals?: number;
}

export const AnimatedCounter: React.FC<AnimatedCounterProps> = ({ value, suffix = "", decimals = 0 }) => {
  const [display, setDisplay] = useState(value);

  useEffect(() => {
    let rafId = 0;
    const startVal = display;
    const delta = value - startVal;
    if (Math.abs(delta) < 0.001) {
      setDisplay(value);
      return;
    }
    const startTime = performance.now();
    const duration = 420;

    const tick = (now: number) => {
      const t = Math.min(1, (now - startTime) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(startVal + delta * eased);
      if (t < 1) rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [value]);

  const formatted =
    decimals > 0 ? display.toFixed(decimals) : Math.round(display).toLocaleString();

  return (
    <span>
      {formatted}
      {suffix}
    </span>
  );
};
