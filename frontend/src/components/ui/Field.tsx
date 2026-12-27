import { useId, useState, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'

import { Icon } from '@/components/ui/Icon'
import { cn } from '@/utils/cn'

export type Need = 'required' | 'optional' | 'conditional'

const NEED_TEXT: Record<Need, string> = {
  required: 'Required',
  optional: 'Optional',
  conditional: 'Required when applicable',
}

/** Label + control + hint + inline error, with the Required/Optional tag the brief asks for. */
function Wrap({
  label,
  need,
  hint,
  error,
  htmlFor,
  children,
}: {
  label: string
  need: Need
  hint?: ReactNode
  error?: string | null
  htmlFor: string
  children: ReactNode
}) {
  return (
    <div className="space-y-1">
      <label htmlFor={htmlFor} className="flex items-baseline justify-between gap-2 text-sm font-semibold">
        <span>
          {label}
          {need === 'required' && <span className="ml-0.5 text-alert-600">*</span>}
        </span>
        <span
          className={cn(
            'text-[11px] font-medium',
            need === 'required' ? 'text-alert-600' : 'text-ink-600',
          )}
        >
          {NEED_TEXT[need]}
        </span>
      </label>
      {children}
      {hint && !error && <p className="text-xs text-ink-600">{hint}</p>}
      {error && (
        <p role="alert" className="text-xs font-medium text-alert-600">
          {error}
        </p>
      )}
    </div>
  )
}

interface BaseProps {
  label: string
  need?: Need
  hint?: ReactNode
  error?: string | null
}

export function TextField({
  label,
  need = 'required',
  hint,
  error,
  className,
  id,
  ...props
}: BaseProps & InputHTMLAttributes<HTMLInputElement>) {
  const generated = useId()
  const fieldId = id ?? generated
  return (
    <Wrap label={label} need={need} hint={hint} error={error} htmlFor={fieldId}>
      <input
        id={fieldId}
        className={cn('field', className)}
        aria-invalid={error ? true : undefined}
        {...props}
      />
    </Wrap>
  )
}

export function PasswordField({
  label,
  need = 'required',
  hint,
  error,
  className,
  id,
  ...props
}: BaseProps & Omit<InputHTMLAttributes<HTMLInputElement>, 'type'>) {
  const generated = useId()
  const fieldId = id ?? generated
  const [shown, setShown] = useState(false)
  return (
    <Wrap label={label} need={need} hint={hint} error={error} htmlFor={fieldId}>
      <div className="relative">
        <input
          id={fieldId}
          type={shown ? 'text' : 'password'}
          className={cn('field pr-12', className)}
          aria-invalid={error ? true : undefined}
          {...props}
        />
        <button
          type="button"
          onClick={() => setShown((value) => !value)}
          aria-label={shown ? 'Hide password' : 'Show password'}
          aria-pressed={shown}
          className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-ink-600 hover:text-ink-900"
        >
          <Icon name={shown ? 'eye-off' : 'eye'} className="size-5" />
        </button>
      </div>
    </Wrap>
  )
}

export function TextArea({
  label,
  need = 'optional',
  hint,
  error,
  className,
  id,
  ...props
}: BaseProps & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const generated = useId()
  const fieldId = id ?? generated
  return (
    <Wrap label={label} need={need} hint={hint} error={error} htmlFor={fieldId}>
      <textarea
        id={fieldId}
        rows={3}
        className={cn('field min-h-24 resize-y', className)}
        aria-invalid={error ? true : undefined}
        {...props}
      />
    </Wrap>
  )
}

export function SelectField({
  label,
  need = 'required',
  hint,
  error,
  options,
  className,
  id,
  ...props
}: BaseProps &
  SelectHTMLAttributes<HTMLSelectElement> & {
    options: ReadonlyArray<{ value: string; label: string }>
  }) {
  const generated = useId()
  const fieldId = id ?? generated
  return (
    <Wrap label={label} need={need} hint={hint} error={error} htmlFor={fieldId}>
      <select
        id={fieldId}
        className={cn('field', className)}
        aria-invalid={error ? true : undefined}
        {...props}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </Wrap>
  )
}

export { Wrap as FieldWrap }
