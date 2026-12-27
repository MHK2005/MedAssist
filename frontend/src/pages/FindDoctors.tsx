import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { DoctorCard } from '@/components/doctors/DoctorCard'
import { FilterPanel } from '@/components/doctors/FilterPanel'
import { searchDoctors } from '@/services/doctors'
import type { DoctorFilters } from '@/types/doctor'

/**
 * Filters live in the URL rather than in component state, so a filtered
 * search can be shared or bookmarked, and so the Consult a Doctor button
 * on an assessment result can land here with ?specialty= already applied.
 */
function readFilters(params: URLSearchParams): DoctorFilters {
  const maxFee = params.get('max_fee')
  return {
    q: params.get('q') ?? undefined,
    specialty: params.get('specialty') ?? undefined,
    city: params.get('city') ?? undefined,
    consult_type: (params.get('consult_type') as DoctorFilters['consult_type']) ?? undefined,
    max_fee: maxFee ? Number(maxFee) : undefined,
    page: Number(params.get('page') ?? 1),
  }
}

export function FindDoctors() {
  const [params, setParams] = useSearchParams()
  const filters = readFilters(params)

  function applyFilters(next: DoctorFilters) {
    const updated = new URLSearchParams()
    Object.entries(next).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        updated.set(key, String(value))
      }
    })
    setParams(updated)
  }

  const { data, isLoading, isError } = useQuery({
    queryKey: ['doctors', filters],
    queryFn: () => searchDoctors(filters),
  })

  const page = filters.page ?? 1
  const lastPage = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Find a doctor</h1>
        <p className="mt-1 text-sm text-ink-600">
          {data ? `${data.total} doctor${data.total === 1 ? '' : 's'} available` : 'Searching…'}
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <FilterPanel filters={filters} onChange={applyFilters} />

        <div className="space-y-4">
          {isLoading && <p className="text-sm text-ink-600">Loading…</p>}
          {isError && <p className="text-sm text-alert-600">Could not load doctors.</p>}

          {data?.items.length === 0 && (
            <Card>
              <p className="text-sm text-ink-600">
                No doctors matched. Try removing a filter.
              </p>
            </Card>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            {data?.items.map((doctor) => (
              <DoctorCard
                key={doctor.id}
                doctor={doctor}
                sessionId={params.get('session')}
              />
            ))}
          </div>

          {lastPage > 1 && (
            <div className="flex items-center gap-3">
              <Button
                variant="secondary"
                disabled={page <= 1}
                onClick={() => applyFilters({ ...filters, page: page - 1 })}
              >
                Previous
              </Button>
              <span className="text-sm text-ink-600">
                Page {page} of {lastPage}
              </span>
              <Button
                variant="secondary"
                disabled={page >= lastPage}
                onClick={() => applyFilters({ ...filters, page: page + 1 })}
              >
                Next
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
