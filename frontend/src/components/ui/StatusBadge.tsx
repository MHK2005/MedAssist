import { Icon } from '@/components/ui/Icon'
import { STATUS_LABELS, type ApplicationStatus } from '@/types/application'
import { cn } from '@/utils/cn'

const TONE: Record<ApplicationStatus, string> = {
  pending: 'bg-slate-100 text-slate-700 ring-slate-300',
  under_review: 'bg-blue-50 text-blue-800 ring-blue-300',
  info_required: 'bg-amber-50 text-amber-900 ring-amber-300',
  verified: 'bg-emerald-50 text-emerald-800 ring-emerald-300',
  rejected: 'bg-red-50 text-red-800 ring-red-300',
  active: 'bg-emerald-50 text-emerald-800 ring-emerald-300',
  suspended: 'bg-red-50 text-red-800 ring-red-300',
  expired: 'bg-orange-50 text-orange-900 ring-orange-300',
}

/** The one place a doctor's verification state is drawn.
 *  "Verified" is only ever shown for the backend status `active`. */
export function StatusBadge({ status, className }: { status: ApplicationStatus; className?: string }) {
  const verified = status === 'active'
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-xs font-bold ring-1',
        TONE[status],
        className,
      )}
    >
      {verified && <Icon name="verified" className="size-4" />}
      {STATUS_LABELS[status]}
    </span>
  )
}
