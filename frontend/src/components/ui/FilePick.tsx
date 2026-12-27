import { useId } from 'react'

import { Icon } from '@/components/ui/Icon'
import { FieldWrap, type Need } from '@/components/ui/Field'

const MAX_MB = 5

/** A file chooser that checks type and size before anything is sent. */
export function FilePick({
  label,
  need,
  hint,
  error,
  file,
  accept = 'image/png,image/jpeg,application/pdf',
  onChange,
}: {
  label: string
  need: Need
  hint?: string
  error?: string | null
  file: File | undefined
  accept?: string
  onChange: (file: File | undefined, problem: string | null) => void
}) {
  const id = useId()
  return (
    <FieldWrap label={label} need={need} hint={hint ?? `PDF, PNG or JPEG, up to ${MAX_MB} MB.`} error={error} htmlFor={id}>
      <label
        htmlFor={id}
        className="flex min-h-12 cursor-pointer items-center gap-3 rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-2.5 text-sm transition-colors hover:border-indigo-400 hover:bg-indigo-50/50"
      >
        <Icon name={file ? 'check' : 'upload'} className={file ? 'size-5 text-emerald-600' : 'size-5 text-slate-500'} />
        <span className="min-w-0 flex-1 truncate">{file ? file.name : 'Choose a file'}</span>
        {file && (
          <button
            type="button"
            className="shrink-0 text-xs font-semibold text-red-700 underline"
            onClick={(event) => {
              event.preventDefault()
              onChange(undefined, null)
            }}
          >
            Remove
          </button>
        )}
      </label>
      <input
        id={id}
        type="file"
        accept={accept}
        className="sr-only"
        onChange={(event) => {
          const chosen = event.target.files?.[0]
          event.target.value = ''
          if (!chosen) return
          if (chosen.size > MAX_MB * 1024 * 1024) return onChange(undefined, `That file is over ${MAX_MB} MB.`)
          if (!/^(image\/(png|jpeg)|application\/pdf)$/.test(chosen.type)) {
            return onChange(undefined, 'Only PDF, PNG and JPEG files are accepted.')
          }
          onChange(chosen, null)
        }}
      />
    </FieldWrap>
  )
}
