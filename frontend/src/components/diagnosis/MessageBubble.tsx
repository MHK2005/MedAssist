import { cn } from '@/utils/cn'

export function MessageBubble({ role, content }: { role: 'user' | 'assistant'; content: string }) {
  const isUser = role === 'user'

  return (
    <div className={cn('flex', isUser ? 'justify-end' : 'justify-start')}>
      <p
        className={cn(
          'animate-rise max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed',
          isUser
            ? 'grad-bg rounded-br-sm font-medium text-white shadow-lg shadow-indigo-900/30'
            : 'glass rounded-bl-sm text-ink-900',
        )}
      >
        {content}
      </p>
    </div>
  )
}
