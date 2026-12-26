"use client";

import { useEffect, useRef, useState, type ElementType, type ReactNode } from "react";

/** true setelah elemen pertama kali terlihat di layar. */
export function useSeen<T extends HTMLElement>(margin = "0px 0px -18% 0px") {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => e.isIntersecting && (setSeen(true), io.disconnect()), { rootMargin: margin });
    io.observe(el);
    return () => io.disconnect();
  }, [margin]);
  return [ref, seen] as const;
}

/** Tahan animasi stabilo dan cap di dalamnya sampai bagian ini terlihat. */
export function WhenSeen({ as: Tag = "div", className = "", children }: { as?: ElementType; className?: string; children: ReactNode }) {
  const [ref, seen] = useSeen<HTMLElement>();
  return (
    <Tag ref={ref} className={`${className} ${seen ? "" : "wait"}`}>
      {children}
    </Tag>
  );
}

/** Angka yang menghitung naik satu kali. Pembaca layar langsung mendapat angka akhirnya. */
export function Count({ to }: { to: number }) {
  const [n, setN] = useState(to);
  useEffect(() => {
    if (to < 2 || matchMedia("(prefers-reduced-motion: reduce)").matches) return setN(to);
    const start = performance.now();
    let raf = requestAnimationFrame(function tick(t) {
      const p = Math.min((t - start) / 700, 1);
      setN(Math.round(to * (1 - (1 - p) ** 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    });
    return () => cancelAnimationFrame(raf);
  }, [to]);
  return (
    <>
      <span aria-hidden="true">{n.toLocaleString("id-ID")}</span>
      <span className="sr-only">{to}</span>
    </>
  );
}
