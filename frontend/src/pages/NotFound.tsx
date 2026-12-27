import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'

export function NotFound() {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="text-ink-600">That route does not exist.</p>
      <Link to="/">
        <Button variant="secondary">Back to home</Button>
      </Link>
    </div>
  )
}
