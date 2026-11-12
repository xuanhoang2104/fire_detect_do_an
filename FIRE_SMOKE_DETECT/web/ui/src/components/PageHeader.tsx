import type { ReactNode } from "react";

interface Props {
  title: string;
  description: string;
  /** Right-aligned extra on the title line (e.g. a count). */
  aside?: ReactNode;
}

/** Page title (28px) and its one-line description; sits right under the status line (spec 5.6). */
export function PageHeader({ title, description, aside }: Props) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
      <div className="flex min-w-0 flex-col gap-1">
        <h1 className="text-2xl leading-8 font-semibold tracking-tight text-ink md:text-[28px] md:leading-9">{title}</h1>
        <p className="text-base text-muted">{description}</p>
      </div>
      {aside}
    </div>
  );
}
