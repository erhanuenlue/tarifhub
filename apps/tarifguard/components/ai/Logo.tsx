/**
 * The primary logo, drawn in the page instead of loaded as a picture: a browser gives an SVG in an <img> none of the page's
 * fonts, so its wordmark would not stand in Inter. The marks and words are those of public/logo-primary.svg, and a unit test
 * holds them to that file.
 */
export function Logo({ className }: { className?: string }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 252 56" fill="none" role="img" aria-label="tarifhub" className={className}>
      <path d="M4 10 C24 10 34 23 50 28" stroke="#06B6D4" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M4 28 L50 28" stroke="#0EA5E9" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M4 46 C24 46 34 33 50 28" stroke="#3B82F6" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="4" cy="10" r="2.2" fill="#06B6D4" />
      <circle cx="4" cy="28" r="2.2" fill="#0EA5E9" />
      <circle cx="4" cy="46" r="2.2" fill="#3B82F6" />
      <rect x="50" y="22.5" width="11" height="11" rx="3" fill="#0EA5E9" />
      <line x1="61" y1="28" x2="72" y2="28" stroke="#0EA5E9" strokeWidth="2" strokeLinecap="round" />
      <circle cx="67" cy="28" r="1.6" fill="#0EA5E9" />
      <text fontFamily="Inter, 'Helvetica Neue', Arial, sans-serif" fontSize="30" x="80" y="37" letterSpacing="0.3">
        <tspan fontWeight="300" fill="#0C4A6E">tarif</tspan>
        <tspan fontWeight="700" fill="#0EA5E9">hub</tspan>
      </text>
    </svg>
  );
}
