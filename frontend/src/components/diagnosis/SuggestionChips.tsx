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
          className="rounded-full min-h-10 border border-ink-300 bg-accent-600/10 px-4 py-1.5 text-sm font-medium text-ink-900 transition-colors hover:bg-accent-600/10 hover:text-ink-900 disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}
