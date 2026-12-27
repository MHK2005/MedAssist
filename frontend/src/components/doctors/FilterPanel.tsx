import { useQuery } from '@tanstack/react-query'

import { Card } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Select } from '@/components/ui/Select'
import { fetchSpecialties } from '@/services/doctors'
import type { DoctorFilters } from '@/types/doctor'

interface FilterPanelProps {
  filters: DoctorFilters
  onChange: (next: DoctorFilters) => void
}

export function FilterPanel({ filters, onChange }: FilterPanelProps) {
  const { data: specialties } = useQuery({
    queryKey: ['specialties'],
    queryFn: fetchSpecialties,
    staleTime: Infinity,
  })

  /** Any filter change resets to page 1, or you can land on an empty page. */
  function set(patch: Partial<DoctorFilters>) {
    onChange({ ...filters, ...patch, page: 1 })
  }

  return (
    <Card className="space-y-4">
      <h2 className="text-sm font-medium">Filters</h2>

      <Input
        label="Name or keyword"
        value={filters.q ?? ''}
        onChange={(event) => set({ q: event.target.value })}
      />

      <Select
        label="Specialty"
        value={filters.specialty ?? ''}
        onChange={(event) => set({ specialty: event.target.value || undefined })}
        options={[{ value: '', label: 'Any specialty' }, ...(specialties ?? [])]}
      />

      <Input
        label="City"
        value={filters.city ?? ''}
        onChange={(event) => set({ city: event.target.value })}
      />

      <Select
        label="Consultation type"
        value={filters.consult_type ?? ''}
        onChange={(event) =>
          set({ consult_type: (event.target.value || undefined) as DoctorFilters['consult_type'] })
        }
        options={[
          { value: '', label: 'Any type' },
          { value: 'online', label: 'Online' },
          { value: 'in_person', label: 'In person' },
        ]}
      />

      <Input
        label="Maximum fee"
        type="number"
        min={0}
        value={filters.max_fee ?? ''}
        onChange={(event) =>
          set({ max_fee: event.target.value === '' ? undefined : Number(event.target.value) })
        }
      />

      <button
        type="button"
        onClick={() => onChange({ page: 1 })}
        className="text-sm text-accent-600 underline"
      >
        Clear all
      </button>
    </Card>
  )
}
