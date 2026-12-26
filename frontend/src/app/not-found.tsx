import { SiteNav } from "@/components/Site";
import { LinkButton } from "@/components/ui";

export default function NotFound() {
  return (
    <>
      <SiteNav />
      <main className="wrap py-24">
        <h1 className="text-4xl font-bold tracking-tight">Halaman ini tidak ditemukan</h1>
        <p className="mt-3 mb-7">Alamatnya mungkin salah ketik atau halamannya sudah dipindahkan.</p>
        <LinkButton href="/">Buka beranda</LinkButton>
      </main>
    </>
  );
}
