import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Icon, type IconName } from '@/components/ui/Icon'
import { MedicalIllustration } from '@/components/ui/MedicalIllustration'
import { useAuth } from '@/hooks/useAuth'
import { dashboardPathFor } from '@/utils/dashboardPath'

const steps: Array<{ title: string; body: string; icon: IconName }> = [
  {
    title: 'Describe how you feel',
    body: 'Answer one question at a time. The assessment asks what is most useful to know next, rather than handing you a long form.',
    icon: 'chat',
  },
  {
    title: 'See what it could be',
    body: 'Get a short list of possible conditions, the symptoms behind each one, and what to do next. Warning signs stop the assessment and send you to urgent care.',
    icon: 'pulse',
  },
  {
    title: 'Talk to a doctor',
    body: 'Book a verified doctor in the right specialty, in person or by video. Your assessment goes with you, so the doctor starts with what you already said.',
    icon: 'video',
  },
]

const trust: Array<{ title: string; body: string; icon: IconName }> = [
  {
    title: 'Doctors are checked',
    body: 'A doctor is listed only after their CNIC, PMDC registration and degree are verified and an administrator approves.',
    icon: 'shield',
  },
  {
    title: 'Documents stay private',
    body: 'CNIC numbers and uploaded documents are encrypted when stored and open only to the administrators reviewing them.',
    icon: 'lock',
  },
  {
    title: 'Warning signs come first',
    body: 'If an answer points to an emergency, the assessment stops and tells you to get urgent care.',
    icon: 'alert',
  },
]

export function Home() {
  const { user } = useAuth()

  return (
    <div className="space-y-20">
      <section className="grid items-center gap-10 pt-4 lg:grid-cols-[minmax(0,1fr)_26rem]">
        <div className="animate-rise">
          <p className="glass inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-semibold text-accent-600">
            <span className="size-2 rounded-full bg-mint-500 animate-pulse-ring" />
            Symptom assessment and online consultation
          </p>
          <h1 className="mt-5 text-4xl leading-[1.1] sm:text-5xl">
            Not sure what your symptoms mean?{' '}
            <span className="gradient-text">Start here, then see a doctor.</span>
          </h1>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-ink-600">
            MedAssist asks about your symptoms, gives a preliminary assessment, and connects you
            with a verified doctor. It supports your decision about what to do next. It does not
            replace a medical professional.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link to="/ai-diagnosis">
              <Button>
                <Icon name="chat" className="size-5" />
                Start a symptom assessment
              </Button>
            </Link>
            <Link to="/find-doctors">
              <Button variant="secondary">
                <Icon name="search" className="size-5" />
                Find a doctor
              </Button>
            </Link>
          </div>
          {user && (
            <p className="mt-5 text-sm text-ink-600">
              Signed in as {user.full_name}.{' '}
              <Link to={dashboardPathFor(user.role)} className="text-accent-600 underline">
                Go to your dashboard
              </Link>
            </p>
          )}
        </div>

        <div className="space-y-4">
          <MedicalIllustration />

          <Card className="border-alert-600/30">
            <h2 className="flex items-center gap-2 font-semibold text-alert-600">
              <Icon name="alert" className="size-5" />
              In an emergency
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-ink-600">
              Severe chest pain, trouble breathing, weakness on one side of the body, sudden
              confusion or heavy bleeding need emergency care now. Do not use an online assessment.
              Call 1122 or go to the nearest emergency department.
            </p>
          </Card>
        </div>
      </section>

      <section>
        <h2 className="text-2xl font-bold">How it works</h2>
        <div className="mt-6 grid gap-5 md:grid-cols-3">
          {steps.map((step, index) => (
            <Card key={step.title} className="transition-transform duration-300 hover:-translate-y-1.5">
              <span className="grad-bg flex size-12 items-center justify-center rounded-xl text-on-accent">
                <Icon name={step.icon} />
              </span>
              <p className="mt-4 text-xs font-bold uppercase tracking-wider text-accent-600">Step {index + 1}</p>
              <h3 className="mt-1 text-lg font-semibold">{step.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-600">{step.body}</p>
            </Card>
          ))}
        </div>
      </section>

      <section>
        <h2 className="text-2xl font-bold">Why you can trust it</h2>
        <div className="mt-6 grid gap-5 md:grid-cols-3">
          {trust.map((item) => (
            <Card key={item.title} className="transition-transform duration-300 hover:-translate-y-1.5">
              <Icon name={item.icon} className="size-8 text-accent-600" />
              <h3 className="mt-3 text-lg font-semibold">{item.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-600">{item.body}</p>
            </Card>
          ))}
        </div>
      </section>
    </div>
  )
}
