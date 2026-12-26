"use client";

import { useApi } from "@/lib/api";

/** Hanya tampil bila Google OAuth sudah dikonfigurasi di server. */
export function GoogleButton() {
  const { data } = useApi<{ enabled: boolean }>("/auth/google/status");
  if (!data?.enabled) return null;
  return (
    <a href="/api/auth/google" className="mt-4 flex min-h-11 w-full items-center justify-center rounded-md border border-edge font-semibold hover:border-ink">
      Lanjutkan dengan Google
    </a>
  );
}
