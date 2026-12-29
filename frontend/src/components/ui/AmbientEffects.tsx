import { useEffect } from 'react'

/**
 * Page-wide background: a soft blue wash, plus the pointer tracking that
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
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-10"
      style={{ background: 'radial-gradient(60rem 30rem at 80% -10%, #dbeafe, transparent 70%)' }}
    />
  )
}
