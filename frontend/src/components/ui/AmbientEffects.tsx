import { useEffect } from 'react'

/**
 * Page-wide background: drifting gradient orbs, plus the pointer tracking that
 * feeds the `.glow` spotlight on cards and the ripple on buttons.
 * Pure CSS and one passive listener; does nothing for reduced-motion users.
 */
export function AmbientEffects() {
  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    function onMove(event: PointerEvent) {
      const card = (event.target as HTMLElement | null)?.closest<HTMLElement>('.glow')
      if (!card) return
      const box = card.getBoundingClientRect()
      card.style.setProperty('--mx', `${event.clientX - box.left}px`)
      card.style.setProperty('--my', `${event.clientY - box.top}px`)
    }

    function onDown(event: PointerEvent) {
      if (reduce) return
      const btn = (event.target as HTMLElement | null)?.closest<HTMLElement>('.btn')
      if (!btn || (btn as HTMLButtonElement).disabled) return
      const box = btn.getBoundingClientRect()
      const size = Math.max(box.width, box.height) * 2
      const dot = document.createElement('span')
      dot.className = 'ripple'
      dot.style.cssText = `width:${size}px;height:${size}px;left:${event.clientX - box.left - size / 2}px;top:${event.clientY - box.top - size / 2}px`
      btn.appendChild(dot)
      setTimeout(() => dot.remove(), 700)
    }

    document.addEventListener('pointermove', onMove, { passive: true })
    document.addEventListener('pointerdown', onDown, { passive: true })
    return () => {
      document.removeEventListener('pointermove', onMove)
      document.removeEventListener('pointerdown', onDown)
    }
  }, [])

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div
        className="absolute -left-40 -top-32 size-[34rem] rounded-full opacity-45 blur-3xl"
        style={{ background: 'radial-gradient(circle, #3b82f6, transparent 65%)', animation: 'drift 30s ease-in-out infinite' }}
      />
      <div
        className="absolute -right-40 top-1/4 size-[36rem] rounded-full opacity-40 blur-3xl"
        style={{ background: 'radial-gradient(circle, #8b5cf6, transparent 65%)', animation: 'drift 36s ease-in-out infinite reverse' }}
      />
      <div
        className="absolute -bottom-48 left-1/4 size-[30rem] rounded-full opacity-30 blur-3xl"
        style={{ background: 'radial-gradient(circle, #c4b5fd, transparent 65%)', animation: 'drift 34s ease-in-out infinite' }}
      />
    </div>
  )
}
