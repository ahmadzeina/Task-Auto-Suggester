export function BrandMark({ size = 34 }: { size?: number }) {
  return (
    <span className="brand-mark" style={{ width: size, height: size }}>
      <svg
        width={size * 0.62}
        height={size * 0.62}
        viewBox="0 0 24 24"
        role="img"
        aria-label="Task Auto-Suggester"
      >
        <path
          d="M4.5 17.5C10 17.5 13.6 6.5 19.5 6.5"
          fill="none"
          stroke="#ece7fd"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <circle cx="4.8" cy="17.4" r="2.1" fill="#a99cf7" />
        <circle cx="19.2" cy="6.6" r="1.5" fill="none" stroke="#ece7fd" strokeWidth="1.5" />
      </svg>
    </span>
  );
}
