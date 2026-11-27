// Variant harness for the monitor page's layout: three structures behind a picker, chosen with ?__variant=.
// Delete this file and its import in routes/index.tsx once one is promoted.
import { useEffect, useState, type ReactNode } from "react";

export type MonitorSections = {
  liveView: ReactNode;
  current: ReactNode;
  health: ReactNode;
  review: ReactNode;
  previous: ReactNode;
  stats: ReactNode;
  activity: ReactNode;
};

const VARIANTS = [
  { id: "stacked", label: "Stacked" },
  { id: "rail", label: "Rail" },
  { id: "bento", label: "Bento" },
] as const;
type VariantId = (typeof VARIANTS)[number]["id"];

/** The live view with the current passage beside it, from extra-large screens. */
function LiveRow({ sections }: { sections: MonitorSections }) {
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
      {sections.liveView}
      {sections.current}
    </div>
  );
}

/** One column: the live row, then every other section full width in order of urgency. */
function Stacked({ sections }: { sections: MonitorSections }) {
  return (
    <div className="flex flex-col gap-4">
      <LiveRow sections={sections} />
      {sections.previous}
      {sections.review}
      {sections.stats}
      {sections.activity}
      {sections.health}
    </div>
  );
}

/** Two columns: the camera, today's numbers and activity; a rail with everything about passages and devices. */
function Rail({ sections }: { sections: MonitorSections }) {
  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
      <div className="flex min-w-0 flex-col gap-4">
        {sections.liveView}
        {sections.stats}
        {sections.activity}
      </div>
      <div className="flex min-w-0 flex-col gap-4">
        {sections.current}
        {sections.previous}
        {sections.review}
        {sections.health}
      </div>
    </div>
  );
}

/** Three columns under the live row: the previous passage, the checks and devices, and recent activity. */
function Bento({ sections }: { sections: MonitorSections }) {
  return (
    <div className="flex flex-col gap-4">
      <LiveRow sections={sections} />
      {sections.stats}
      <div className="grid items-start gap-4 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-4">{sections.previous ?? sections.review}</div>
        <div className="flex min-w-0 flex-col gap-4">
          {sections.previous && sections.review}
          {sections.health}
        </div>
        <div className="min-w-0">{sections.activity}</div>
      </div>
    </div>
  );
}

const LAYOUTS: Record<VariantId, (props: { sections: MonitorSections }) => ReactNode> = {
  stacked: Stacked,
  rail: Rail,
  bento: Bento,
};

function readVariant(): VariantId {
  const value = new URLSearchParams(window.location.search).get("__variant");
  return VARIANTS.find((variant) => variant.id === value)?.id ?? VARIANTS[0].id;
}

/** The monitor page's sections, arranged in the layout the URL names. */
export function MonitorLayoutVariants({ sections }: { sections: MonitorSections }) {
  const [variant, setVariant] = useState<VariantId>(VARIANTS[0].id);
  const [hidden, setHidden] = useState(false);

  useEffect(() => setVariant(readVariant()), []);

  const choose = (next: VariantId) => {
    const url = new URL(window.location.href);
    url.searchParams.set("__variant", next);
    window.history.replaceState(window.history.state, "", url);
    setVariant(next);
  };

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (
        event.defaultPrevented ||
        event.altKey ||
        event.ctrlKey ||
        event.metaKey ||
        event.shiftKey
      )
        return;
      const target = event.target as HTMLElement | null;
      if (target?.closest("input, textarea, select, [contenteditable='true']")) return;
      if (event.key === "h" || event.key === "H") {
        setHidden((value) => !value);
        return;
      }
      const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
      if (!step) return;
      event.preventDefault();
      const index = VARIANTS.findIndex((item) => item.id === readVariant());
      const next = VARIANTS[(index + step + VARIANTS.length) % VARIANTS.length];
      if (next) choose(next.id);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const Layout = LAYOUTS[variant];
  return (
    <>
      <style>{PICKER_CSS}</style>
      <div className="variant-picker-select" hidden={hidden}>
        <select
          aria-label="Variant"
          value={variant}
          onChange={(event) => choose(event.target.value as VariantId)}
        >
          <optgroup label="Structure">
            {VARIANTS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </optgroup>
        </select>
        <svg
          aria-hidden="true"
          viewBox="0 0 16 16"
          width="12"
          height="12"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="m4 6 4 4 4-4" />
        </svg>
      </div>
      <Layout sections={sections} />
    </>
  );
}

// Deliberately outside the design system: the picker is chrome, not part of what is being judged.
const PICKER_CSS = `
.variant-picker-select { position: relative; display: inline-block; max-width: 100%; margin-bottom: 16px; color: rgb(255 255 255); }
.variant-picker-select[hidden] { display: none; }
.variant-picker-select select {
  all: unset; box-sizing: border-box; max-width: 100%; padding: 10px 36px 10px 16px; border-radius: 999px;
  background: rgb(20 20 20 / 0.92); box-shadow: inset 0 0 0 1px rgb(255 255 255 / 0.1);
  font: 500 13px/1 system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; cursor: pointer;
}
.variant-picker-select select:focus-visible { outline: 2px solid rgb(255 255 255 / 0.7); outline-offset: 2px; }
.variant-picker-select option, .variant-picker-select optgroup { color: #111; background: #fff; }
.variant-picker-select svg { position: absolute; top: 50%; right: 14px; translate: 0 -50%; pointer-events: none; color: rgb(255 255 255 / 0.6); }
`;
