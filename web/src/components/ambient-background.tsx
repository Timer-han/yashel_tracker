/** Soft, slowly drifting gradient blobs behind every page -- green/gold/silver,
 * tuned to stay subtle in both themes via color-mix against the theme-aware vars. */
export function AmbientBackground() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div
        className="animate-drift absolute -inset-[10%]"
        style={{
          backgroundImage: `
            radial-gradient(32% 28% at 15% 10%, color-mix(in srgb, var(--gold-500) 16%, transparent), transparent 70%),
            radial-gradient(50% 42% at 85% 8%, color-mix(in srgb, var(--primary-600) 24%, transparent), transparent 70%),
            radial-gradient(36% 32% at 10% 90%, color-mix(in srgb, var(--silver-500) 10%, transparent), transparent 70%),
            radial-gradient(42% 38% at 90% 92%, color-mix(in srgb, var(--primary-700) 18%, transparent), transparent 70%)
          `,
        }}
      />
    </div>
  );
}
