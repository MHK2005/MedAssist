import type { ReactNode } from 'react'

import { cn } from '@/utils/cn'

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn('glass glow animate-rise rounded-2xl p-6', className)}>{children}</div>
  )
}
