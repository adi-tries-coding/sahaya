export function Bone({ className = "" }: { className?: string }) {
  return <div className={`skeleton-bone ${className}`} />;
}

export function HomeSkeleton() {
  return (
    <main className="mx-auto max-w-3xl px-6 pt-20 md:px-16">
      <Bone className="h-3 w-40" />
      <Bone className="mt-8 h-16 w-64" />
      <Bone className="mt-6 h-8 w-80" />
      <Bone className="mt-6 h-20 w-full max-w-xl" />
      <div className="mt-10 flex gap-4">
        <Bone className="h-12 w-40" />
        <Bone className="h-12 w-28" />
      </div>
    </main>
  );
}

export function AuthSkeleton() {
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <Bone className="h-10 w-48" />
      <Bone className="mt-8 h-16 w-full" />
      <Bone className="mt-4 h-16 w-full" />
      <Bone className="mt-6 h-12 w-full" />
    </main>
  );
}

export function CourtyardSkeleton() {
  return (
    <div className="grid min-h-screen md:grid-cols-[220px_1fr]">
      <aside className="border-r border-leaf/10 p-6">
        <Bone className="h-9 w-28" />
        <div className="mt-8 space-y-3">
          <Bone className="h-4 w-24" />
          <Bone className="h-4 w-20" />
          <Bone className="h-4 w-16" />
          <Bone className="h-4 w-14" />
          <Bone className="h-4 w-24" />
        </div>
      </aside>
      <section className="p-6 md:p-10">
        <Bone className="h-4 w-2/3" />
        <div className="skeleton-card mt-8 max-w-xl p-6">
          <div className="skeleton-bone h-8 w-48 bg-moss/40" />
          <div className="skeleton-bone mt-4 h-16 w-full bg-moss/30" />
        </div>
        <Bone className="mt-10 h-14 w-full" />
      </section>
    </div>
  );
}

export function PageSkeleton() {
  return (
    <main className="mx-auto max-w-3xl p-8">
      <Bone className="h-4 w-24" />
      <Bone className="mt-4 h-10 w-56" />
      <Bone className="mt-3 h-4 w-80" />
      <div className="skeleton-card mt-8 p-6">
        <div className="skeleton-bone h-6 w-40 bg-moss/40" />
        <div className="skeleton-bone mt-4 h-24 w-full bg-moss/25" />
      </div>
      <div className="skeleton-card mt-6 p-6">
        <div className="skeleton-bone h-6 w-32 bg-moss/40" />
        <div className="skeleton-bone mt-4 h-16 w-full bg-moss/25" />
      </div>
    </main>
  );
}
