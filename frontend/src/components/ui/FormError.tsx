export function FormError({ message }: { message: string | null }) {
  if (!message) return null

  return (
    <p role="alert" className="rounded border border-alert-600/30 bg-alert-600/5 px-3 py-2 text-sm text-alert-600">
      {message}
    </p>
  )
}
