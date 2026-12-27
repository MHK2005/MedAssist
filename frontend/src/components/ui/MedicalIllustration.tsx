import { Icon, type IconName } from '@/components/ui/Icon'

const FLOATERS: Array<{ icon: IconName; label: string; className: string; delay: string }> = [
  { icon: 'steth', label: 'Doctors', className: 'left-0 top-10', delay: '0s' },
  { icon: 'dna', label: 'Assessment', className: 'right-0 top-24', delay: '1.5s' },
  { icon: 'pulse', label: 'Monitoring', className: 'bottom-8 left-6', delay: '3s' },
]

/**
 * Decorative 3D-style anatomical heart on glass panels. Pure SVG and CSS:
 * no images to load and no data, so nothing here can be mistaken for a result.
 */
export function MedicalIllustration() {
  return (
    <div className="scene relative mx-auto aspect-square w-full max-w-md" aria-hidden="true">
      <div className="tilt relative h-full w-full">
        {/* back glass plate */}
        <div className="glass absolute inset-4 z-0 -rotate-6 rounded-[2.5rem] opacity-60" />
        {/* front glass plate */}
        <div className="glass absolute inset-10 z-10 rotate-3 rounded-[2.25rem]" />

        <svg viewBox="0 0 320 320" className="absolute inset-0 z-20 h-full w-full animate-float">
          <defs>
            <radialGradient id="heart-fill" cx="35%" cy="30%" r="80%">
              <stop offset="0" stopColor="#f5d0fe" />
              <stop offset="0.35" stopColor="#c084fc" />
              <stop offset="0.7" stopColor="#6d28d9" />
              <stop offset="1" stopColor="#312e81" />
            </radialGradient>
            <linearGradient id="vein" x1="0" x2="1">
              <stop offset="0" stopColor="#bfdbfe" />
              <stop offset="1" stopColor="#ddd6fe" />
            </linearGradient>
            <radialGradient id="halo" cx="50%" cy="50%" r="50%">
              <stop offset="0" stopColor="#a78bfa" stopOpacity="0.55" />
              <stop offset="1" stopColor="#a78bfa" stopOpacity="0" />
            </radialGradient>
            <filter id="soft"><feGaussianBlur stdDeviation="1.2" /></filter>
          </defs>

          <circle cx="160" cy="165" r="120" fill="url(#halo)" />
          {/* orbit rings */}
          <ellipse cx="160" cy="170" rx="128" ry="38" fill="none" stroke="url(#vein)" strokeOpacity="0.55" strokeWidth="1.5" transform="rotate(-18 160 170)" />
          <ellipse cx="160" cy="170" rx="112" ry="30" fill="none" stroke="url(#vein)" strokeOpacity="0.35" strokeWidth="1" transform="rotate(24 160 170)" />

          <g className="heartbeat">
            {/* vessels */}
            <path d="M138 78c-2-18 8-34 22-38M172 78c2-16 14-26 30-26" fill="none" stroke="url(#vein)" strokeWidth="9" strokeLinecap="round" />
            {/* heart body */}
            <path
              d="M160 258c-58-38-92-72-92-116 0-30 22-52 50-52 18 0 34 10 42 26 8-16 24-26 42-26 28 0 50 22 50 52 0 44-34 78-92 116z"
              fill="url(#heart-fill)"
            />
            {/* highlight */}
            <path d="M102 120c2-16 14-26 30-26" fill="none" stroke="#fff" strokeOpacity="0.7" strokeWidth="6" strokeLinecap="round" filter="url(#soft)" />
            {/* inner vessel lines */}
            <path d="M160 100c-6 30-4 62 6 96M126 140c18 6 36 6 54-2" fill="none" stroke="#ede9fe" strokeOpacity="0.35" strokeWidth="2" strokeLinecap="round" />
          </g>

          {/* pulse line */}
          <path d="M36 292h70l14-26 18 48 16-36 10 14h120" fill="none" stroke="url(#vein)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" opacity="0.9" />
        </svg>

        {FLOATERS.map((item) => (
          <div
            key={item.label}
            className={`glass absolute z-30 flex items-center gap-2 rounded-2xl px-3 py-2 text-xs font-semibold text-white animate-float ${item.className}`}
            style={{ animationDelay: item.delay }}
          >
            <span className="grad-bg flex size-7 items-center justify-center rounded-lg">
              <Icon name={item.icon} className="size-4" />
            </span>
            {item.label}
          </div>
        ))}
      </div>
    </div>
  )
}
