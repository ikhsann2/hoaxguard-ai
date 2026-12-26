"use client";

import { useApi } from "@/lib/api";

/** Hanya tampil bila Google OAuth sudah dikonfigurasi di server. */
export function GoogleButton() {
  const { data } = useApi<{ enabled: boolean }>("/auth/google/status");
  if (!data?.enabled) return null;
  return (
    <a href="/api/auth/google" className="mt-4 flex min-h-11 w-full items-center justify-center rounded-md border border-[#8a9bb5] font-semibold hover:border-navy">
      Lanjutkan dengan Google
    </a>
  );
}
