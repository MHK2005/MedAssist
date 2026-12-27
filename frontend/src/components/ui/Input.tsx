import { useId, type InputHTMLAttributes, type ReactNode } from 'react'

import { cn } from '@/utils/cn'

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  hint?: ReactNode
}

export function Input({ label, hint, className, id, ...props }: FieldProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId

  return (
    <div className="space-y-1">
      <label htmlFor={inputId} className="block text-sm font-semibold">
        {label}
      </label>
      <input
        id={inputId}
        className={cn('field', className)}
        {...props}
      />
      {hint && <p className="text-xs text-ink-600">{hint}</p>}
    </div>
  )
}
