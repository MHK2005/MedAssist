import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'

import { ScheduleEditor } from '@/components/schedule/ScheduleEditor'
import { Button } from '@/components/ui/Button'
import { Combobox } from '@/components/ui/Combobox'
import { FilePick } from '@/components/ui/FilePick'
import { PasswordField, SelectField, TextArea, TextField } from '@/components/ui/Field'
import { FormError } from '@/components/ui/FormError'
import { Icon } from '@/components/ui/Icon'
import { Stepper } from '@/components/ui/Stepper'
import { useAuth } from '@/hooks/useAuth'
import { ApiError } from '@/services/apiClient'
import { uploadDocument } from '@/services/application'
import { fetchSpecialties } from '@/services/doctors'
import { SPECIALTIES, type DoctorRegisterPayload } from '@/types'
import { DOCUMENT_LABELS, type DocumentKind } from '@/types/application'
import { WEEKDAYS } from '@/types/doctor'
import { cn } from '@/utils/cn'
import {
  emptySchedule,
  scheduleError,
  scheduleToWindows,
  summariseDay,
  type ConsultationType,
  type Schedule,
} from '@/utils/schedule'

const STEPS = ['Personal', 'Professional', 'Practice', 'Submit']
const DRAFT_KEY = 'medassist.doctor_draft'

interface FormState {
  full_name: string
  surname: string
  email: string
  phone: string
  password: string
  confirm: string
  license_number: string
  specialty: string
  degree: 'MBBS' | 'BDS'
  university: string
  graduation_year: string
  postgraduate_qualifications: string
  additional_certifications: string
  additional_specialties: string
  experience_years: string
  bio: string
  previous_affiliations: string
  cnic: string
  hospital_name: string
  clinic_address: string
  city: string
  languages: string
  consultation_type: ConsultationType
  consultation_fee: string
  accept_terms: boolean
  accept_privacy: boolean
  declare_accurate: boolean
  authorize_verification: boolean
}

const BLANK: FormState = {
  full_name: '', surname: '', email: '', phone: '', password: '', confirm: '',
  license_number: '', specialty: '', degree: 'MBBS', university: '', graduation_year: '',
  postgraduate_qualifications: '', additional_certifications: '', additional_specialties: '',
  experience_years: '', bio: '', previous_affiliations: '', cnic: '',
  hospital_name: '', clinic_address: '', city: '', languages: '',
  consultation_type: 'both', consultation_fee: '',
  accept_terms: false, accept_privacy: false, declare_accurate: false, authorize_verification: false,
}

type Errors = Partial<Record<string, string>>
type Files = Partial<Record<DocumentKind, File>>

const GENERAL = 'general_medicine'
const thisYear = new Date().getFullYear()

function loadDraft(): { form: FormState; schedule: Schedule; step: number } {
  try {
    const raw = sessionStorage.getItem(DRAFT_KEY)
    if (raw) {
      const saved = JSON.parse(raw) as { form: FormState; schedule: Schedule; step: number }
      // Passwords and files are never written to storage.
      return { ...saved, form: { ...BLANK, ...saved.form, password: '', confirm: '' } }
    }
  } catch {
    /* a damaged draft is simply ignored */
  }
  return { form: BLANK, schedule: emptySchedule(), step: 0 }
}

function validate(step: number, f: FormState, schedule: Schedule, files: Files): Errors {
  const e: Errors = {}
  const need = (key: keyof FormState, message: string) => {
    if (!String(f[key]).trim()) e[key] = message
  }

  if (step === 0) {
    need('full_name', 'Enter your full legal name.')
    if (f.full_name.trim() && f.full_name.trim().length < 3) e.full_name = 'That name is too short.'
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(f.email.trim())) e.email = 'Enter a valid email address.'
    if (!/^(\+92|0092|0)?3\d{9}$/.test(f.phone.replace(/[\s\-()]/g, ''))) {
      e.phone = 'Enter a Pakistani mobile number, for example 0300 1234567.'
    }
    if (f.password.length < 8) e.password = 'Use at least 8 characters.'
    else if (!/[a-z]/.test(f.password) || !/[A-Z]/.test(f.password) || !/\d/.test(f.password)) {
      e.password = 'Use an uppercase letter, a lowercase letter and a number.'
    }
    if (f.confirm !== f.password) e.confirm = 'The passwords do not match.'
  }

  if (step === 1) {
    need('license_number', 'Enter your PMDC registration number.')
    need('specialty', 'Choose your primary specialty.')
    need('university', 'Enter your medical college or university.')
    const year = Number(f.graduation_year)
    if (!f.graduation_year || year < 1960 || year > thisYear) e.graduation_year = `Enter a year between 1960 and ${thisYear}.`
    if (f.specialty && f.specialty !== GENERAL && !f.postgraduate_qualifications.trim()) {
      e.postgraduate_qualifications = 'A specialist needs a postgraduate qualification, for example FCPS, MD, MS or MRCP.'
    }
    if (f.cnic.replace(/\D/g, '').length !== 13) e.cnic = 'A CNIC has 13 digits, for example 42101-1234567-1.'
    for (const kind of ['pmdc_certificate', 'degree', 'cnic_front', 'cnic_back'] as const) {
      if (!files[kind]) e[kind] = 'This document is required.'
    }
    if (f.specialty && f.specialty !== GENERAL && !files.specialization_certificate) {
      e.specialization_certificate = 'Upload the certificate for your specialist qualification.'
    }
    if (f.experience_years && (Number(f.experience_years) < 0 || Number(f.experience_years) > 70)) {
      e.experience_years = 'Enter a number between 0 and 70.'
    }
  }

  if (step === 2) {
    const fee = Number(f.consultation_fee)
    if (f.consultation_fee === '' || Number.isNaN(fee) || fee < 0) e.consultation_fee = 'Enter a fee in PKR, 0 or more.'
    if (f.consultation_type !== 'online') {
      need('hospital_name', 'Enter the clinic or hospital name.')
      need('clinic_address', 'Enter the clinic address.')
      need('city', 'Enter the city.')
    }
    const problem = scheduleError(schedule, f.consultation_type, true)
    if (problem) e.schedule = problem
  }

  if (step === 3) {
    if (!f.accept_terms) e.accept_terms = 'Accept the terms to continue.'
    if (!f.accept_privacy) e.accept_privacy = 'Accept the privacy policy to continue.'
    if (!f.declare_accurate) e.declare_accurate = 'Confirm that your information is accurate.'
    if (!f.authorize_verification) e.authorize_verification = 'Authorise MedAssist to verify your credentials.'
  }
  return e
}

export function DoctorRegister() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const draft = useMemo(loadDraft, [])

  const [step, setStep] = useState(draft.step)
  const [form, setForm] = useState<FormState>(draft.form)
  const [schedule, setSchedule] = useState<Schedule>(draft.schedule)
  const [files, setFiles] = useState<Files>({})
  const [photo, setPhoto] = useState<File | undefined>()
  const [errors, setErrors] = useState<Errors>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [progress, setProgress] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const specialties = useQuery({ queryKey: ['specialties'], queryFn: fetchSpecialties, staleTime: Infinity })
  const specialtyOptions = specialties.data ?? SPECIALTIES
  const isSpecialist = form.specialty !== '' && form.specialty !== GENERAL

  // The draft keeps what was typed if the page is refreshed. No passwords, no files.
  useEffect(() => {
    const { password: _p, confirm: _c, ...safe } = form
    sessionStorage.setItem(DRAFT_KEY, JSON.stringify({ form: { ...safe, password: '', confirm: '' }, schedule, step }))
  }, [form, schedule, step])

  function set<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }))
    setErrors((current) => (current[key] ? { ...current, [key]: undefined } : current))
  }

  function setFile(kind: DocumentKind) {
    return (file: File | undefined, problem: string | null) => {
      setFiles((current) => ({ ...current, [kind]: file }))
      setErrors((current) => ({ ...current, [kind]: problem ?? undefined }))
    }
  }

  function next() {
    const found = validate(step, form, schedule, files)
    setErrors(found)
    if (Object.values(found).some(Boolean)) return
    setStep((current) => current + 1)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  function back() {
    setErrors({})
    setStep((current) => Math.max(0, current - 1))
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  /** Edit from the review page: go to that step, nothing is lost. */
  function edit(target: number) {
    setErrors({})
    setStep(target)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  async function submit() {
    // Re-check every step, so nothing slips through the review page.
    for (const s of [0, 1, 2, 3]) {
      const found = validate(s, form, schedule, files)
      if (Object.values(found).some(Boolean)) {
        setErrors(found)
        setStep(s)
        return
      }
    }
    setSubmitError(null)
    setIsSubmitting(true)

    const optional = (value: string) => (value.trim() === '' ? null : value.trim())
    const payload: DoctorRegisterPayload = {
      role: 'doctor',
      email: form.email.trim(),
      password: form.password,
      full_name: form.full_name.trim(),
      surname: optional(form.surname),
      phone: form.phone.trim(),
      specialty: form.specialty,
      license_number: form.license_number.trim(),
      cnic: form.cnic.trim(),
      degree: form.degree,
      university: form.university.trim(),
      graduation_year: Number(form.graduation_year),
      postgraduate_qualifications: optional(form.postgraduate_qualifications),
      additional_certifications: optional(form.additional_certifications),
      additional_specialties: optional(form.additional_specialties),
      previous_affiliations: optional(form.previous_affiliations),
      hospital_name: optional(form.hospital_name),
      clinic_address: optional(form.clinic_address),
      languages: optional(form.languages),
      bio: optional(form.bio),
      experience_years: form.experience_years === '' ? null : Number(form.experience_years),
      consultation_type: form.consultation_type,
      consultation_fee: form.consultation_fee,
      city: optional(form.city),
      availability: scheduleToWindows(schedule),
      accept_terms: form.accept_terms,
      accept_privacy: form.accept_privacy,
      declare_accurate: form.declare_accurate,
      authorize_verification: form.authorize_verification,
    }

    try {
      setProgress('Creating your account…')
      await register(payload)
    } catch (caught) {
      setIsSubmitting(false)
      setProgress(null)
      setSubmitError(
        caught instanceof ApiError
          ? caught.message
          : 'Could not reach the server. Check that the backend is running.',
      )
      return
    }

    // The account exists. A failed upload does not undo it: the doctor lands
    // on the status page, which lists exactly what is still missing.
    const queue: Array<[DocumentKind, File]> = [
      ...(Object.entries(files) as Array<[DocumentKind, File | undefined]>).filter(
        (entry): entry is [DocumentKind, File] => Boolean(entry[1]),
      ),
      ...(photo ? ([['profile_picture', photo]] as Array<[DocumentKind, File]>) : []),
    ]
    let failed = 0
    for (const [index, [kind, file]] of queue.entries()) {
      setProgress(`Uploading documents (${index + 1} of ${queue.length})…`)
      try {
        await uploadDocument(kind, file)
      } catch {
        failed += 1
      }
    }
    sessionStorage.removeItem(DRAFT_KEY)
    navigate('/doctor/application', { replace: true, state: { justSubmitted: true, failedUploads: failed } })
  }

  const specialtyText = specialtyOptions.find((o) => o.value === form.specialty)?.label ?? ''
  const fileRows: Array<[DocumentKind, string]> = [
    ['pmdc_certificate', DOCUMENT_LABELS.pmdc_certificate],
    ['degree', DOCUMENT_LABELS.degree],
    ['cnic_front', DOCUMENT_LABELS.cnic_front],
    ['cnic_back', DOCUMENT_LABELS.cnic_back],
    ...(isSpecialist ? ([['specialization_certificate', DOCUMENT_LABELS.specialization_certificate]] as Array<[DocumentKind, string]>) : []),
  ]

  return (
    <div className="mx-auto max-w-3xl pb-12">
      <header className="mb-6 text-center text-white">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-white/30 bg-white/10 px-3 py-1 text-xs font-semibold">
          <Icon name="verified" className="size-4 text-emerald-300" /> PMDC Credential Verification
        </span>
        <h1 className="mt-4 text-3xl font-extrabold md:text-4xl">Join MedAssist as a Doctor</h1>
        <p className="mx-auto mt-2 max-w-xl text-sm text-ink-600 md:text-base">
          Expand your practice, connect with patients, and offer professional healthcare consultations.
        </p>
      </header>

      <section className="paper p-5 md:p-8" aria-label="Doctor application">
        <Stepper steps={STEPS} current={step} onJump={edit} />

        <div key={step} className="animate-rise mt-8 space-y-5">
          {step === 0 && (
            <>
              <StepTitle title="Personal information" text="Used to create your account and contact you." />
              <TextField label="Full legal name" value={form.full_name} error={errors.full_name}
                onChange={(e) => set('full_name', e.target.value)} autoComplete="name"
                hint="Exactly as it appears on your PMDC registration." />
              <TextField label="Surname" need="optional" value={form.surname} error={errors.surname}
                onChange={(e) => set('surname', e.target.value)}
                hint="Only if it is not already part of your full legal name." />
              <div className="grid gap-5 sm:grid-cols-2">
                <TextField label="Email address" type="email" value={form.email} error={errors.email}
                  onChange={(e) => set('email', e.target.value)} autoComplete="email"
                  hint="We email a link to verify it." />
                <TextField label="Phone number" type="tel" value={form.phone} error={errors.phone}
                  onChange={(e) => set('phone', e.target.value)} autoComplete="tel" placeholder="0300 1234567" />
              </div>
              <div className="grid gap-5 sm:grid-cols-2">
                <PasswordField label="Password" value={form.password} error={errors.password}
                  onChange={(e) => set('password', e.target.value)} autoComplete="new-password"
                  hint="8+ characters with upper case, lower case and a number." />
                <PasswordField label="Confirm password" value={form.confirm} error={errors.confirm}
                  onChange={(e) => set('confirm', e.target.value)} autoComplete="new-password" />
              </div>
              <FilePick label="Profile photograph" need="optional" file={photo}
                accept="image/png,image/jpeg"
                hint="A clear face photo, PNG or JPEG. Patients see it on your profile. Needed before verification; you can add it later."
                error={errors.photo}
                onChange={(file, problem) => {
                  setPhoto(file)
                  setErrors((c) => ({ ...c, photo: problem ?? undefined }))
                }} />
            </>
          )}

          {step === 1 && (
            <>
              <StepTitle title="Professional information" text="This is what the administrator checks against the PMDC register." />
              <div className="grid gap-5 sm:grid-cols-2">
                <TextField label="PMDC registration / license number" value={form.license_number}
                  error={errors.license_number} onChange={(e) => set('license_number', e.target.value)} />
                <Combobox label="Primary medical specialty" options={specialtyOptions} value={form.specialty}
                  error={errors.specialty} onChange={(v) => set('specialty', v)} placeholder="Type to search"
                  hint="General medicine needs only an MBBS. Any other specialty needs a postgraduate qualification." />
              </div>
              <div className="grid gap-5 sm:grid-cols-2">
                <SelectField label="Registered medical qualification" value={form.degree}
                  options={[{ value: 'MBBS', label: 'MBBS' }, { value: 'BDS', label: 'BDS' }]}
                  onChange={(e) => set('degree', e.target.value as 'MBBS' | 'BDS')} />
                <TextField label="Graduation year" type="number" inputMode="numeric" value={form.graduation_year}
                  error={errors.graduation_year} onChange={(e) => set('graduation_year', e.target.value)} />
              </div>
              <TextField label="Medical college / university" value={form.university} error={errors.university}
                onChange={(e) => set('university', e.target.value)} />
              <TextField label="Postgraduate qualifications" need={isSpecialist ? 'required' : 'conditional'}
                value={form.postgraduate_qualifications} error={errors.postgraduate_qualifications}
                onChange={(e) => set('postgraduate_qualifications', e.target.value)}
                hint="For example FCPS Cardiology, MD, MS, MRCP. Required for any specialty other than General medicine." />
              <div className="grid gap-5 sm:grid-cols-2">
                <TextField label="Additional certifications" need="optional" value={form.additional_certifications}
                  onChange={(e) => set('additional_certifications', e.target.value)} />
                <TextField label="Additional specialties" need="optional" value={form.additional_specialties}
                  onChange={(e) => set('additional_specialties', e.target.value)} />
              </div>
              <div className="grid gap-5 sm:grid-cols-2">
                <TextField label="Years of experience" need="optional" type="number" inputMode="numeric"
                  value={form.experience_years} error={errors.experience_years}
                  onChange={(e) => set('experience_years', e.target.value)} />
                <TextField label="Previous hospital affiliations" need="optional" value={form.previous_affiliations}
                  onChange={(e) => set('previous_affiliations', e.target.value)} />
              </div>
              <TextArea label="Professional biography" need="optional" value={form.bio} maxLength={2000}
                onChange={(e) => set('bio', e.target.value)} hint="Shown to patients on your profile." />

              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:p-5">
                <p className="flex items-center gap-2 font-semibold">
                  <Icon name="lock" className="size-5 text-indigo-700" /> Identity and registration evidence
                </p>
                <p className="mt-1 text-xs text-ink-600">
                  Stored encrypted. Only you and MedAssist administrators can ever open these. An
                  uploaded certificate is not proof by itself: it is checked against the PMDC register.
                </p>
                <div className="mt-4 space-y-5">
                  <TextField label="CNIC number" value={form.cnic} error={errors.cnic} inputMode="numeric"
                    onChange={(e) => set('cnic', e.target.value)} placeholder="42101-1234567-1" />
                  <div className="grid gap-5 sm:grid-cols-2">
                    {fileRows.map(([kind, label]) => (
                      <FilePick key={kind} label={label} need={kind === 'specialization_certificate' ? 'conditional' : 'required'}
                        file={files[kind]} error={errors[kind]} onChange={setFile(kind)} />
                    ))}
                  </div>
                </div>
              </div>
            </>
          )}

          {step === 2 && (
            <>
              <StepTitle title="Practice information" text="How and when patients can consult you." />
              <fieldset>
                <legend className="mb-2 flex justify-between text-sm font-semibold">
                  <span>Consultation type <span className="text-alert-600">*</span></span>
                  <span className="text-[11px] font-medium text-alert-600">Required</span>
                </legend>
                <div className="grid gap-3 sm:grid-cols-3">
                  {([['online', 'Online consultation', 'video'], ['in_clinic', 'In-clinic consultation', 'building'], ['both', 'Both', 'steth']] as const).map(([value, label, icon]) => (
                    <label key={value}
                      className={cn('flex min-h-14 cursor-pointer items-center gap-3 rounded-2xl border-2 px-4 py-3 text-sm font-semibold transition-colors',
                        form.consultation_type === value ? 'border-indigo-600 bg-indigo-50 text-indigo-800' : 'border-slate-200 hover:border-slate-300')}>
                      <input type="radio" name="consultation_type" className="sr-only" checked={form.consultation_type === value}
                        onChange={() => {
                          set('consultation_type', value)
                          // Hours are typed per consultation type, so start clean when it changes.
                          setSchedule(emptySchedule())
                        }} />
                      <Icon name={icon} className="size-5" /> {label}
                    </label>
                  ))}
                </div>
              </fieldset>

              <TextField label="Consultation fee (PKR)" type="number" inputMode="decimal" min={0}
                value={form.consultation_fee} error={errors.consultation_fee}
                onChange={(e) => set('consultation_fee', e.target.value)} />

              <div className="grid gap-5 sm:grid-cols-2">
                <TextField label="Clinic / hospital name" need={form.consultation_type === 'online' ? 'optional' : 'required'}
                  value={form.hospital_name} error={errors.hospital_name} onChange={(e) => set('hospital_name', e.target.value)} />
                <TextField label="City" need={form.consultation_type === 'online' ? 'optional' : 'required'}
                  value={form.city} error={errors.city} onChange={(e) => set('city', e.target.value)} />
              </div>
              <TextField label="Clinic address" need={form.consultation_type === 'online' ? 'optional' : 'required'}
                value={form.clinic_address} error={errors.clinic_address} onChange={(e) => set('clinic_address', e.target.value)} />
              <TextField label="Additional practice information" need="optional" value={form.languages}
                onChange={(e) => set('languages', e.target.value)} hint="For example languages spoken or services offered." />

              <div>
                <p className="mb-1 flex justify-between text-sm font-semibold">
                  <span>Available days and time slots <span className="text-alert-600">*</span></span>
                  <span className="text-[11px] font-medium text-alert-600">Required</span>
                </p>
                <p className="mb-3 text-xs text-ink-600">
                  Add one or more time slots per day, an optional break, or mark a day unavailable.
                  Patients can book any free slot inside these hours.
                </p>
                <ScheduleEditor value={schedule} onChange={(s) => { setSchedule(s); setErrors((c) => ({ ...c, schedule: undefined })) }}
                  consultation={form.consultation_type} />
                {errors.schedule && <p role="alert" className="mt-2 text-sm font-medium text-alert-600">{errors.schedule}</p>}
              </div>
            </>
          )}

          {step === 3 && (
            <>
              <StepTitle title="Review and submit" text="Check everything. Use Edit to change a section; nothing you typed is lost." />
              <Review title="Personal information" onEdit={() => edit(0)} rows={[
                ['Full legal name', [form.full_name, form.surname].filter(Boolean).join(' ')],
                ['Email', form.email], ['Phone', form.phone],
                ['Profile photograph', photo ? photo.name : 'Not added yet'],
              ]} />
              <Review title="Professional information" onEdit={() => edit(1)} rows={[
                ['PMDC number', form.license_number], ['Specialty', specialtyText],
                ['Qualification', `${form.degree}, ${form.university}, ${form.graduation_year}`],
                ['Postgraduate', form.postgraduate_qualifications || '—'],
                ['Experience', form.experience_years ? `${form.experience_years} years` : '—'],
                ['CNIC', `ending ${form.cnic.replace(/\D/g, '').slice(-4)}`],
              ]} />
              <Review title="Practice information" onEdit={() => edit(2)} rows={[
                ['Consultation', { online: 'Online', in_clinic: 'In clinic', both: 'Online and in clinic' }[form.consultation_type]],
                ['Fee', `PKR ${Number(form.consultation_fee || 0).toLocaleString()}`],
                ['Clinic', [form.hospital_name, form.clinic_address, form.city].filter(Boolean).join(', ') || '—'],
                ...schedule.map((day, i) => [WEEKDAYS[i], summariseDay(day)] as [string, string]),
              ]} />
              <Review title="Documents" onEdit={() => edit(1)} rows={fileRows.map(([kind, label]) => [label, files[kind]?.name ?? 'Missing'] as [string, string])} />

              <fieldset className="space-y-1 rounded-2xl border border-slate-200 p-4">
                <legend className="px-1 text-sm font-semibold">Declarations <span className="text-alert-600">*</span> <span className="text-[11px] font-medium text-alert-600">Required</span></legend>
                {([
                  ['accept_terms', <>I accept the MedAssist <a href="/about" target="_blank" rel="noreferrer" className="underline">Terms and Conditions</a>.</>],
                  ['accept_privacy', <>I accept the MedAssist <a href="/about" target="_blank" rel="noreferrer" className="underline">Privacy Policy</a>.</>],
                  ['declare_accurate', 'I declare that the professional information I submitted is accurate.'],
                  ['authorize_verification', 'I authorise MedAssist to verify my credentials with the Pakistan Medical & Dental Council and to review the documents I uploaded.'],
                ] as const).map(([key, text]) => (
                  <div key={key}>
                    <label className="flex min-h-11 cursor-pointer items-start gap-3 py-2 text-sm">
                      <input type="checkbox" className="mt-0.5 size-5 shrink-0 accent-indigo-600" checked={form[key]}
                        onChange={(e) => set(key, e.target.checked)} />
                      <span>{text}</span>
                    </label>
                    {errors[key] && <p role="alert" className="pl-8 text-xs font-medium text-alert-600">{errors[key]}</p>}
                  </div>
                ))}
              </fieldset>

              <p className="rounded-xl bg-indigo-50 p-4 text-sm text-indigo-900">
                Submitting does <strong>not</strong> make you visible to patients. An administrator
                checks your PMDC registration and documents first, and you are notified of the result.
              </p>
            </>
          )}
        </div>

        <FormError message={submitError} />
        {progress && (
          <p role="status" className="mt-4 flex items-center gap-2 text-sm font-medium text-indigo-800">
            <span className="size-4 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" /> {progress}
          </p>
        )}

        <div className="mt-8 flex flex-wrap items-center justify-between gap-3">
          {step > 0 ? (
            <Button variant="secondary" onClick={back} disabled={isSubmitting}>
              <Icon name="back" className="size-4" /> Back
            </Button>
          ) : (
            <span />
          )}
          {step < 3 ? (
            <Button onClick={next}>Continue <Icon name="next" className="size-4" /></Button>
          ) : (
            <Button onClick={() => void submit()} disabled={isSubmitting}>
              {isSubmitting ? 'Submitting…' : 'Submit & Create Doctor Account'}
            </Button>
          )}
        </div>
      </section>

      <p className="mt-6 text-center text-sm text-white/90">
        Already applied?{' '}
        <Link to="/doctor/login" className="font-semibold underline">Doctor log in</Link>
      </p>
    </div>
  )
}

function StepTitle({ title, text }: { title: string; text: string }) {
  return (
    <div>
      <h2 className="text-xl font-bold">{title}</h2>
      <p className="mt-0.5 text-sm text-ink-600">{text}</p>
    </div>
  )
}

function Review({
  title,
  rows,
  onEdit,
}: {
  title: string
  rows: Array<[string, string]>
  onEdit: () => void
}) {
  return (
    <section className="rounded-2xl border border-slate-200">
      <header className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-4 py-2.5 rounded-t-2xl">
        <h3 className="text-sm font-bold">{title}</h3>
        <button type="button" onClick={onEdit}
          className="flex min-h-9 items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:underline">
          <Icon name="edit" className="size-4" /> Edit
        </button>
      </header>
      <dl className="grid gap-x-6 gap-y-2 p-4 text-sm sm:grid-cols-2">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt className="text-xs text-ink-600">{label}</dt>
            <dd className={cn('break-words font-medium', value === 'Missing' && 'text-alert-600')}>{value || '—'}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
