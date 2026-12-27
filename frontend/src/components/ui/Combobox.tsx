import { useEffect, useId, useMemo, useRef, useState } from 'react'

import { FieldWrap, type Need } from '@/components/ui/Field'
import { cn } from '@/utils/cn'

/** A type-to-search dropdown over a fixed list. The value is always one of the options. */
export function Combobox({
  label,
  need = 'required',
  hint,
  error,
  options,
  value,
  onChange,
  placeholder = 'Search…',
}: {
  label: string
  need?: Need
  hint?: string
  error?: string | null
  options: ReadonlyArray<{ value: string; label: string }>
  value: string
  onChange: (value: string) => void
  placeholder?: string
}) {
  const id = useId()
  const listId = `${id}-list`
  const selected = options.find((o) => o.value === value)
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const root = useRef<HTMLDivElement>(null)

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase()
    return q ? options.filter((o) => o.label.toLowerCase().includes(q)) : options
  }, [options, query])

  useEffect(() => {
    function close(event: MouseEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  function choose(next: string) {
    onChange(next)
    setQuery('')
    setOpen(false)
  }

  return (
    <FieldWrap label={label} need={need} hint={hint} error={error} htmlFor={id}>
      <div ref={root} className="relative">
        <input
          id={id}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-invalid={error ? true : undefined}
          autoComplete="off"
          className="field"
          placeholder={placeholder}
          value={open ? query : (selected?.label ?? '')}
          onFocus={() => {
            setOpen(true)
            setQuery('')
            setActive(0)
          }}
          onChange={(event) => {
            setQuery(event.target.value)
            setOpen(true)
            setActive(0)
          }}
          onKeyDown={(event) => {
            if (event.key === 'ArrowDown') {
              event.preventDefault()
              setActive((i) => Math.min(i + 1, matches.length - 1))
            } else if (event.key === 'ArrowUp') {
              event.preventDefault()
              setActive((i) => Math.max(i - 1, 0))
            } else if (event.key === 'Enter' && open && matches[active]) {
              event.preventDefault()
              choose(matches[active].value)
            } else if (event.key === 'Escape') {
              setOpen(false)
            }
          }}
        />
        {open && (
          <ul
            id={listId}
            role="listbox"
            className="absolute z-20 mt-1 max-h-60 w-full overflow-auto rounded-xl border border-slate-200 bg-white p-1 shadow-xl"
          >
            {matches.length === 0 && <li className="px-3 py-2 text-sm text-ink-600">No match.</li>}
            {matches.map((option, index) => (
              <li
                key={option.value}
                role="option"
                aria-selected={option.value === value}
                onMouseDown={(event) => {
                  event.preventDefault()
                  choose(option.value)
                }}
                onMouseEnter={() => setActive(index)}
                className={cn(
                  'cursor-pointer rounded-lg px-3 py-2.5 text-sm',
                  index === active && 'bg-indigo-50',
                  option.value === value && 'font-semibold text-indigo-700',
                )}
              >
                {option.label}
              </li>
            ))}
          </ul>
        )}
      </div>
    </FieldWrap>
  )
}
