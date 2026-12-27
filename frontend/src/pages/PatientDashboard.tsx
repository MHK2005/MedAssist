import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { ActionTile, Stat, WelcomeBanner } from '@/components/ui/DashboardParts'
import { useAuth } from '@/hooks/useAuth'

export function PatientDashboard() {
  const { user } = useAuth()

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <WelcomeBanner name={user?.full_name} email={user?.email} role="Patient">
        <Stat label="City" value={user?.patient_profile?.city ?? 'Not set'} />
        <Stat label="Date of birth" value={user?.patient_profile?.date_of_birth ?? 'Not set'} />
      </WelcomeBanner>

      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
        <ActionTile
          icon="chat"
          title="Symptom assessment"
          body="Describe how you are feeling and get a preliminary list of possible conditions."
        >
          <Link to="/ai-diagnosis">
            <Button>Start assessment</Button>
          </Link>
          <Link to="/patient/diagnosis-history">
            <Button variant="secondary">View history</Button>
          </Link>
        </ActionTile>

        <ActionTile
          icon="calendar"
          title="Appointments"
          body="Book a consultation, or review the ones you already have."
        >
          <Link to="/find-doctors">
            <Button>Find a doctor</Button>
          </Link>
          <Link to="/patient/appointments">
            <Button variant="secondary">My appointments</Button>
          </Link>
        </ActionTile>

        <ActionTile
          icon="file"
          title="Medical records"
          body="Upload reports to share with the doctors you see."
        >
          <Link to="/patient/records">
            <Button variant="secondary">Manage records</Button>
          </Link>
        </ActionTile>
      </div>
    </div>
  )
}
