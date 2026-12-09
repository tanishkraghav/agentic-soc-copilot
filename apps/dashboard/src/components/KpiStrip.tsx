"use client";

export interface KpiItem {
  label: string;
  value: string;
  sub: string;
  subTone?: "emerald" | "indigo" | "violet" | "muted";
}

const SUB_TONE: Record<NonNullable<KpiItem["subTone"]>, string> = {
  emerald: "text-emerald-400",
  indigo: "text-indigo-400",
  violet: "text-purple-400",
  muted: "text-slate-400",
};

export function KpiStrip({ items }: { items: KpiItem[] }) {
  return (
    <section className="grid grid-cols-1 divide-y divide-[#212534] border-b border-[#212534] bg-[#10131b] sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4">
      {items.map((item) => (
        <div key={item.label} className="px-5 py-3.5">
          <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            {item.label}
          </p>
          <div className="mt-1 flex items-baseline gap-2.5">
            <span className="font-mono text-2xl font-semibold tracking-tight text-white tabular-nums">
              {item.value}
            </span>
            <span className={`font-mono text-xs ${SUB_TONE[item.subTone ?? "muted"]}`}>
              {item.sub}
            </span>
          </div>
        </div>
      ))}
    </section>
  );
}
