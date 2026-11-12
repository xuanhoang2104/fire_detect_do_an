/** Page title (28px) and its one-line description; sits right under the status line (spec 5.6). */
export function PageHeader({ title, description }: { title: string; description: string }) {
  return (
    <div className="flex flex-col gap-1">
      <h1 className="text-2xl leading-8 font-semibold tracking-tight text-ink md:text-[28px] md:leading-9">{title}</h1>
      <p className="text-base text-muted">{description}</p>
    </div>
  );
}
