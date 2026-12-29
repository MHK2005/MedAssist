import { Card } from '@/components/ui/Card'

export function About() {
  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="text-3xl font-semibold">About MedAssist</h1>

      <p className="text-ink-600">
        MedAssist is a final year project at NED University of Engineering and Technology. It
        combines a doctor booking platform with an AI assistant, and it is built
        to show how the two can work together. It is not a medical service, and nothing in it has
        been clinically validated.
      </p>

      <Card>
        <h2 className="text-lg font-medium">How the AI assistant works</h2>
        <ul className="mt-3 list-inside list-disc space-y-2 text-sm text-ink-600">
          <li>It is a general pre-trained language model. It was not trained or clinically tested by this project.</li>
          <li>Warning signs are checked by fixed rules before the model is asked.</li>
          <li>Doctors, fees and free times come from the MedAssist database.</li>
          <li>It can be wrong. It does not diagnose and does not replace a doctor.</li>
        </ul>
      </Card>

      <Card>
        <h2 className="text-lg font-medium">Your data</h2>
        <p className="mt-2 text-sm text-ink-600">
          Medical records you upload are visible to you, and to a doctor only while you have an
          appointment with them. Messages to the AI assistant are processed by an outside AI service, so do
          not put personal details in them. During development only made-up test data is used.
        </p>
      </Card>
    </div>
  )
}
