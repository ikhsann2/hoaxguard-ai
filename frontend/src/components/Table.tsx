import type { ReactNode } from "react";

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-left text-[0.95rem] [&_td]:py-3 [&_td]:pr-5 [&_td]:align-top [&_tbody_tr]:border-b [&_tbody_tr]:border-line">
        <thead className="border-b border-navy">
          <tr>
            {head.map((h) => (
              <th key={h} scope="col" className="py-2 pr-5 font-semibold">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}
