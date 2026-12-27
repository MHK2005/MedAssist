import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { ActionTile, Stat, WelcomeBanner } from '@/components/ui/DashboardParts'
import { Icon } from '@/components/ui/Icon'
import { useAuth } from '@/hooks/useAuth'
import { fetchMyApplication } from '@/services/application'
import { SPECIALTIES } from '@/types'
import { STATUS_HELP, STATUS_LABELS } from '@/types/application'

export function DoctorDashboard() {
  const { user } = useAuth()
  const profile = user?.doctor_profile
  const application = useQuery({ queryKey: ['my-application'], queryFn: fetchMyApplication })
  const specialtyLabel =
    SPECIALTIES.find((item) => item.value === profile?.specialty)?.label ?? profile?.specialty

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <WelcomeBanner name={user?.full_name} email={user?.email} role="Doctor">
        <Stat label="Specialty" value={specialtyLabel ?? 'Not set'} />
        <Stat label="Licence" value={profile?.license_number ?? 'Not set'} />
        <Stat
          label="Experience"
          value={profile?.experience_years != null ? `${profile.experience_years} years` : 'Not set'}
        />
        <Stat label="Fee" value={profile?.consultation_fee ?? 'Not set'} />
      </WelcomeBanner>

      {application.data && !application.data.is_public && (
        <div className="glass flex flex-wrap items-center justify-between gap-4 rounded-3xl border-alert-600/40 bg-red-400/10 p-6">
          <div className="max-w-2xl">
            <h2 className="flex items-center gap-2 text-base font-semibold text-alert-600">
              <Icon name="alert" className="size-5" />
              Application: {STATUS_LABELS[application.data.status]}
            </h2>
            <p className="mt-1 text-sm text-ink-600">
              {STATUS_HELP[application.data.status]} Your profile does not appear in patient search
              until it is Active.
              {application.data.missing_documents.length > 0 &&
                ` ${application.data.missing_documents.length} required document(s) are still missing.`}
            </p>
          </div>
          <Link to="/doctor/application">
            <Button>Open my application</Button>
          </Link>
        </div>
      )}

      <div className="grid gap-5 md:grid-cols-2">
        <ActionTile
          icon="calendar"
          title="Your schedule"
          body="Review requests, confirm appointments, and set the hours you work."
        >
          <Link to="/doctor/appointments">
            <Button>Appointments</Button>
          </Link>
          <Link to="/doctor/availability">
            <Button variant="secondary">Availability</Button>
          </Link>
        </ActionTile>
      </div>
    </div>
  )
}
