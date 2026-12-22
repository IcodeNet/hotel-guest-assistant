export function Logo({ size = 40 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="19" fill="none" stroke="#E7C98A" strokeWidth="1.5" />
      <path d="M8 25c4-3 8-3 12 0s8 3 12 0" fill="none" stroke="#E7C98A" strokeWidth="1.5" />
      <path d="M8 30c4-3 8-3 12 0s8 3 12 0" fill="none" stroke="#7FB2D9" strokeWidth="1.5" />
      <circle cx="20" cy="15" r="4" fill="#E7C98A" />
    </svg>
  );
}

export function PersonIcon() {
  return (
    <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#8C2350" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" />
    </svg>
  );
}
