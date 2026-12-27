export function TypingDots() {
  return (
    <div className="flex justify-start" aria-live="polite" aria-label="Assistant is typing">
      <span className="flex gap-1 rounded-2xl rounded-bl-sm glass px-4 py-3">
        {[0, 150, 300].map((delay) => (
          <span
            key={delay}
            className="size-1.5 animate-bounce rounded-full bg-accent-600"
            style={{ animationDelay: `${delay}ms` }}
          />
        ))}
      </span>
    </div>
  )
}
