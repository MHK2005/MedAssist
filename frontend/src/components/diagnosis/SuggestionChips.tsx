import type { QuestionOption } from '@/types/diagnosis'

interface SuggestionChipsProps {
  options: QuestionOption[]
  onPick: (option: QuestionOption) => void
  disabled: boolean
}

export function SuggestionChips({ options, onPick, disabled }: SuggestionChipsProps) {
  if (options.length === 0) return null

  return (
    <div className="flex flex-wrap gap-2">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          disabled={disabled}
          onClick={() => onPick(option)}
          className="rounded-full min-h-10 border border-white/40 bg-white/15 px-4 py-1.5 text-sm font-medium text-white transition-colors hover:bg-white/25 hover:text-white disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}
