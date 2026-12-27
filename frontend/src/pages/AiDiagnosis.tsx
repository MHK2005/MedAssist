import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { FormError } from '@/components/ui/FormError'
import { Icon } from '@/components/ui/Icon'
import { AssistantChat } from '@/components/diagnosis/AssistantChat'
import { ChatWindow } from '@/components/diagnosis/ChatWindow'
import { RedFlagAlert } from '@/components/diagnosis/RedFlagAlert'
import { ResultPanel } from '@/components/diagnosis/ResultPanel'
import { useAuth } from '@/hooks/useAuth'
import { useDiagnosisSession } from '@/hooks/useDiagnosisSession'
import { fetchAssistantStatus } from '@/services/assistant'
import { Role } from '@/types'

export function AiDiagnosis() {
  const { user } = useAuth()
  const session = useDiagnosisSession()
  const assistant = useQuery({ queryKey: ['assistant-status'], queryFn: fetchAssistantStatus, enabled: !!user })
  const [guided, setGuided] = useState(false)

  if (!user) {
    return (
      <Card className="max-w-xl">
        <h1 className="text-2xl font-semibold">AI symptom assessment</h1>
        <p className="mt-2 text-ink-600">
          Assessments are saved to your record, so you need an account to use this.
        </p>
        <div className="mt-4 flex gap-3">
          <Link to="/login">
            <Button>Log in</Button>
          </Link>
          <Link to="/register">
            <Button variant="secondary">Register</Button>
          </Link>
        </div>
      </Card>
    )
  }

  if (user.role !== Role.Patient) {
    return (
      <Card className="max-w-xl">
        <h1 className="text-2xl font-semibold">AI symptom assessment</h1>
        <p className="mt-2 text-ink-600">
          This is a patient feature. Your account is registered as a {user.role}.
        </p>
      </Card>
    )
  }

  if (assistant.data?.enabled && !guided) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold">MedAssist AI assistant</h1>
            <p className="mt-1 max-w-2xl text-sm text-ink-600">
              Talk about your symptoms, ask about doctors and their free times, or ask how the website works.
              General information only, not a diagnosis.
            </p>
          </div>
          <Button variant="secondary" onClick={() => setGuided(true)}>Use the guided questionnaire</Button>
        </div>
        <AssistantChat />
        <p className="text-xs text-ink-600">
          For chest pain, trouble breathing, stroke signs or heavy bleeding, go to an emergency department. Do not rely on this chat.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-5">
      {assistant.data?.enabled && (
        <Button variant="secondary" onClick={() => setGuided(false)}>Back to the AI assistant</Button>
      )}
      <div>
        <h1 className="text-2xl font-semibold">AI symptom assessment</h1>
        <p className="mt-1 max-w-2xl text-sm text-ink-600">
          Answer a few questions about how you are feeling. You will get a preliminary list of
          possible conditions and a suggestion of what to do next. This does not replace a
          qualified healthcare professional.
        </p>
      </div>

      <FormError message={session.error} />

      {session.messages.length === 0 && !session.isBusy && (
        <Card className="max-w-xl">
          <span className="grad-bg flex size-14 items-center justify-center rounded-2xl text-white shadow-lg shadow-indigo-900/40">
            <Icon name="steth" className="size-7" />
          </span>
          <p className="mt-4 text-sm text-ink-600">
            Nothing is recorded until you start. You can stop at any point.
          </p>
          <Button className="mt-4" onClick={() => void session.start()}>
            <Icon name="chat" className="size-5" />
            Start assessment
          </Button>
        </Card>
      )}

      {session.messages.length > 0 && (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="space-y-4">
            <ChatWindow
              messages={session.messages}
              suggestions={session.suggestions}
              isBusy={session.isBusy}
              isFinished={session.isFinished}
              onSend={(text) => void session.send(text)}
            />

            {session.emergency && <RedFlagAlert emergency={session.emergency} />}

            {session.assessment && (
              <ResultPanel assessment={session.assessment} onRestart={() => void session.start()} />
            )}

            {session.isFinished && (
              <Button variant="secondary" onClick={() => void session.start()}>
                Start a new assessment
              </Button>
            )}
          </div>

          <aside className="space-y-3">
            {!session.isFinished && (
              <Card>
                <h2 className="text-sm font-medium">Finished describing things?</h2>
                <p className="mt-1 text-xs text-ink-600">
                  You can stop answering and get an assessment from what you have already said.
                </p>
                <Button
                  variant="secondary"
                  className="mt-3 w-full"
                  disabled={session.isBusy}
                  onClick={() => void session.finishEarly()}
                >
                  Assess now
                </Button>
              </Card>
            )}

            <Card>
              <h2 className="text-sm font-medium">Important</h2>
              <p className="mt-1 text-xs text-ink-600">
                If you have severe chest pain, trouble breathing, weakness on one side, confusion
                or heavy bleeding, stop and seek urgent medical care rather than continuing here.
              </p>
            </Card>
          </aside>
        </div>
      )}
    </div>
  )
}
