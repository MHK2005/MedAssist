import { useEffect, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { FormError } from '@/components/ui/FormError'
import { Icon } from '@/components/ui/Icon'
import { Input } from '@/components/ui/Input'
import { Select } from '@/components/ui/Select'
import { Stars } from '@/components/ui/Stars'
import { useAuth } from '@/hooks/useAuth'
import { ApiError, fetchBlobUrl } from '@/services/apiClient'
import { fetchMe, updateMyProfile, uploadDocument, type ProfileChanges } from '@/services/application'
import { fetchMyAvailability } from '@/services/doctors'
import { SPECIALTIES } from '@/types'
import type { DoctorMe } from '@/types/application'
import { WEEKDAYS } from '@/types/doctor'
import { cn } from '@/utils/cn'
import { formatFee, specialtyLabel } from '@/utils/format'

const TYPE_LABEL = { online: 'Online consultation', in_clinic: 'In-clinic consultation', both: 'Online and in-clinic' } as const

/** Verified only ever means the backend status is active. */
function badge(me: DoctorMe): { text: string; tone: string; icon: 'verified' | 'alert' | 'clock' } {
  if (me.status === 'active') return { text: 'Verified', tone: 'bg-emerald-50 text-emerald-800 ring-emerald-300', icon: 'verified' }
  if (me.status === 'suspended') return { text: 'Suspended', tone: 'bg-red-50 text-red-800 ring-red-300', icon: 'alert' }
  if (me.status === 'rejected') return { text: 'Not approved', tone: 'bg-red-50 text-red-800 ring-red-300', icon: 'alert' }
  if (me.status === 'expired' || me.reverify_reason) {
    return { text: 'Reverification Required', tone: 'bg-orange-50 text-orange-900 ring-orange-300', icon: 'alert' }
  }
  return { text: 'Pending Verification', tone: 'bg-amber-50 text-amber-900 ring-amber-300', icon: 'clock' }
}

function Row({ label, value }: { label: string; value: string | number | null | undefined }) {
  return (
    <div className="grid grid-cols-[9rem_1fr] gap-3 py-1.5 text-sm">
      <dt className="text-ink-600">{label}</dt>
      <dd className="break-words font-medium">{value === null || value === undefined || value === '' ? 'Not set' : value}</dd>
    </div>
  )
}

export function DoctorProfile() {
  const { refreshUser } = useAuth()
  const queryClient = useQueryClient()
  const { data: me, isLoading, isError } = useQuery({ queryKey: ['doctor-me'], queryFn: fetchMe })
  const hours = useQuery({ queryKey: ['my-availability'], queryFn: fetchMyAvailability })

  const [editing, setEditing] = useState<'practice' | 'credentials' | null>(null)
  const [photo, setPhoto] = useState<string | null>(null)
  const [notice, setNotice] = useState<{ tone: 'ok' | 'warn'; text: string } | null>(null)
  const [error, setError] = useState<string | null>(null)

  // The photo is private to its owner until the doctor is live, so it is fetched with the token.
  useEffect(() => {
    if (!me?.has_photo) return
    let url: string | null = null
    let cancelled = false
    fetchBlobUrl('/doctors/me/documents/profile_picture')
      .then((u) => { url = u; if (!cancelled) setPhoto(u) })
      .catch(() => undefined)
    return () => { cancelled = true; if (url) URL.revokeObjectURL(url) }
  }, [me?.has_photo, me?.status])

  const save = useMutation({
    mutationFn: (changes: ProfileChanges) => updateMyProfile(changes),
    onSuccess: (result) => {
      setEditing(null)
      setError(null)
      setNotice(
        result.reverification_triggered
          ? { tone: 'warn', text: `You changed ${result.sensitive_fields_changed.join(', ').replace(/_/g, ' ')}. Your profile is hidden from patients until an administrator rechecks your PMDC registration.` }
          : result.sensitive_fields_changed.length
            ? { tone: 'ok', text: 'Saved. These details will be checked when your application is reviewed.' }
            : { tone: 'ok', text: 'Profile updated.' },
      )
      void queryClient.invalidateQueries({ queryKey: ['doctor-me'] })
      void queryClient.invalidateQueries({ queryKey: ['my-application'] })
      void refreshUser()
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : 'Could not save.'),
  })

  const changePhoto = useMutation({
    mutationFn: (file: File) => uploadDocument('profile_picture', file),
    onSuccess: () => {
      setNotice({ tone: 'ok', text: 'Photograph updated.' })
      void queryClient.invalidateQueries({ queryKey: ['doctor-me'] })
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : 'Could not upload.'),
  })

  if (isLoading) return <p className="text-sm text-ink-600">Loading…</p>
  if (isError || !me) return <p className="text-sm text-alert-600">Could not load your profile.</p>

  const b = badge(me)
  const byDay = WEEKDAYS.map((name, i) => ({
    name,
    slots: (hours.data ?? []).filter((h) => h.weekday === i),
  }))
  const qualifications = [me.degree, me.postgraduate_qualifications].filter(Boolean).join(', ')

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Card className="relative overflow-hidden">
        <div className="flex flex-wrap items-center gap-5">
          <div className="relative">
            {photo ? (
              <img src={photo} alt={`${me.full_name}`} className="size-24 rounded-3xl object-cover ring-2 ring-white/40" />
            ) : (
              <span className="grad-bg flex size-24 items-center justify-center rounded-3xl text-3xl font-extrabold text-white">
                {me.full_name.replace(/^dr\.?\s+/i, '').charAt(0).toUpperCase()}
              </span>
            )}
            <label className="absolute -bottom-2 -right-2 flex size-10 cursor-pointer items-center justify-center rounded-full bg-white text-indigo-700 shadow-lg hover:bg-indigo-50"
              title="Update photograph">
              <Icon name="edit" className="size-5" />
              <span className="sr-only">Update photograph</span>
              <input type="file" accept="image/png,image/jpeg" className="sr-only" disabled={changePhoto.isPending}
                onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) changePhoto.mutate(f) }} />
            </label>
          </div>
          <div className="min-w-0 flex-1">
            <h1 className="text-2xl font-bold md:text-3xl">{me.full_name}</h1>
            <p className="mt-0.5 text-accent-600">{specialtyLabel(me.specialty)}</p>
            <p className="mt-1 text-sm text-ink-600">{qualifications || 'Qualifications not set'}</p>
            <p className="mt-1 text-sm">PMDC <span className="font-mono font-semibold">{me.license_number}</span>
              {me.public_id && <span className="text-ink-600"> · ID {me.public_id}</span>}</p>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <span className={cn('inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ring-1', b.tone)}>
                <Icon name={b.icon} className="size-4" /> {b.text}
              </span>
              <Stars value={me.rating_average} count={me.rating_count} />
            </div>
          </div>
        </div>
        <div className="mt-5 flex flex-wrap gap-3">
          <Button onClick={() => { setEditing('practice'); setNotice(null) }}>Edit profile</Button>
          <Link to="/doctor/availability"><Button variant="secondary">Manage availability</Button></Link>
          <Link to="/doctor/application"><Button variant="secondary">View verification status</Button></Link>
        </div>
      </Card>

      {notice && (
        <p role="status" className={cn('rounded-2xl border p-4 text-sm font-medium',
          notice.tone === 'warn' ? 'border-amber-300/60 bg-amber-400/15' : 'border-emerald-300/60 bg-emerald-400/15')}>
          {notice.text}
        </p>
      )}
      <FormError message={error} />

      {editing === 'practice' && (
        <PracticeForm me={me} busy={save.isPending} onCancel={() => setEditing(null)}
          onSave={(c) => save.mutate(c)} onCredentials={() => setEditing('credentials')} />
      )}
      {editing === 'credentials' && (
        <CredentialsForm me={me} busy={save.isPending} onCancel={() => setEditing(null)} onSave={(c) => save.mutate(c)} />
      )}

      <div className="grid gap-5 md:grid-cols-2">
        <Card>
          <h2 className="flex items-center gap-2 text-lg font-semibold"><Icon name="steth" className="size-5" /> Professional information</h2>
          <dl className="mt-3 divide-y divide-white/10">
            <Row label="Qualifications" value={qualifications} />
            <Row label="Institution" value={me.university} />
            <Row label="Graduation year" value={me.graduation_year} />
            <Row label="Experience" value={me.experience_years != null ? `${me.experience_years} years` : null} />
            <Row label="Other specialties" value={me.additional_specialties} />
            <Row label="Certifications" value={me.additional_certifications} />
            <Row label="Previous hospitals" value={me.previous_affiliations} />
          </dl>
          {me.bio && <p className="mt-3 rounded-xl bg-white/10 p-3 text-sm">{me.bio}</p>}
        </Card>

        <Card>
          <h2 className="flex items-center gap-2 text-lg font-semibold"><Icon name="building" className="size-5" /> Practice information</h2>
          <dl className="mt-3 divide-y divide-white/10">
            <Row label="Clinic / hospital" value={me.hospital_name} />
            <Row label="City" value={me.city} />
            <Row label="Address" value={me.clinic_address} />
            <Row label="Consultation" value={me.consultation_type ? TYPE_LABEL[me.consultation_type] : null} />
            <Row label="Fee" value={formatFee(me.consultation_fee)} />
            <Row label="Other information" value={me.languages} />
          </dl>
        </Card>
      </div>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-lg font-semibold"><Icon name="clock" className="size-5" /> Availability</h2>
          <Link to="/doctor/availability" className="text-sm font-semibold underline">Manage</Link>
        </div>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {byDay.map((d) => (
            <li key={d.name} className="flex justify-between gap-3 rounded-xl bg-white/10 px-4 py-2.5 text-sm">
              <span className="font-semibold">{d.name}</span>
              <span className={d.slots.length ? '' : 'text-ink-600'}>
                {d.slots.length
                  ? d.slots.map((s) => `${s.start_time.slice(0, 5)}–${s.end_time.slice(0, 5)}`).join(', ')
                  : 'Unavailable'}
              </span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  )
}

function PracticeForm({ me, busy, onSave, onCancel, onCredentials }: {
  me: DoctorMe; busy: boolean; onSave: (c: ProfileChanges) => void; onCancel: () => void; onCredentials: () => void
}) {
  const [f, setF] = useState({
    bio: me.bio ?? '', consultation_fee: me.consultation_fee ?? '', city: me.city ?? '',
    hospital_name: me.hospital_name ?? '', clinic_address: me.clinic_address ?? '', languages: me.languages ?? '',
    experience_years: me.experience_years?.toString() ?? '', phone: me.phone ?? '',
  })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((c) => ({ ...c, [k]: e.target.value }))
  function submit(event: FormEvent) {
    event.preventDefault()
    onSave({
      bio: f.bio, consultation_fee: f.consultation_fee || undefined, city: f.city, hospital_name: f.hospital_name,
      clinic_address: f.clinic_address, languages: f.languages, phone: f.phone || undefined,
      experience_years: f.experience_years === '' ? null : Number(f.experience_years),
    })
  }
  return (
    <Card>
      <form onSubmit={submit} className="space-y-4">
        <h2 className="text-lg font-semibold">Edit profile</h2>
        <p className="text-sm text-ink-600">Fee, biography, clinic and contact details can change at any time without a new PMDC check.</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <Input label="Consultation fee (PKR)" type="number" min={0} value={f.consultation_fee} onChange={set('consultation_fee')} />
          <Input label="Years of experience" type="number" min={0} max={70} value={f.experience_years} onChange={set('experience_years')} />
          <Input label="Clinic / hospital name" value={f.hospital_name} onChange={set('hospital_name')} />
          <Input label="City" value={f.city} onChange={set('city')} />
          <Input label="Phone" type="tel" value={f.phone} onChange={set('phone')} />
          <Input label="Other practice information" value={f.languages} onChange={set('languages')} />
        </div>
        <Input label="Clinic address" value={f.clinic_address} onChange={set('clinic_address')} />
        <label className="block space-y-1 text-sm font-semibold">
          Professional biography
          <textarea className="field min-h-28 font-normal" maxLength={2000} value={f.bio} onChange={set('bio')} />
        </label>
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</Button>
          <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
          <button type="button" onClick={onCredentials} className="ml-auto text-sm font-semibold underline">
            Edit name, PMDC number or qualifications…
          </button>
        </div>
      </form>
    </Card>
  )
}

function CredentialsForm({ me, busy, onSave, onCancel }: {
  me: DoctorMe; busy: boolean; onSave: (c: ProfileChanges) => void; onCancel: () => void
}) {
  const [f, setF] = useState({
    full_name: me.full_name, license_number: me.license_number, specialty: me.specialty,
    degree: (me.degree ?? 'MBBS') as 'MBBS' | 'BDS', university: me.university ?? '',
    graduation_year: me.graduation_year?.toString() ?? '', postgraduate_qualifications: me.postgraduate_qualifications ?? '',
    additional_certifications: me.additional_certifications ?? '', additional_specialties: me.additional_specialties ?? '',
  })
  const [confirmed, setConfirmed] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((c) => ({ ...c, [k]: e.target.value }))
  const live = me.status === 'active' || me.status === 'verified'

  function submit(event: FormEvent) {
    event.preventDefault()
    onSave({ ...f, graduation_year: Number(f.graduation_year) })
  }
  return (
    <Card className="border-amber-300/50">
      <form onSubmit={submit} className="space-y-4">
        <h2 className="text-lg font-semibold">Edit credentials</h2>
        <p role="note" className="flex gap-2 rounded-xl bg-amber-400/15 p-3 text-sm">
          <Icon name="alert" className="size-5 shrink-0" />
          <span>
            Your legal name, PMDC number, qualifications and specialty are what verification vouched for.
            {live ? ' Changing any of them takes your profile offline until an administrator rechecks it.' : ' Changes are checked when your application is reviewed.'}
          </span>
        </p>
        <div className="grid gap-4 sm:grid-cols-2">
          <Input label="Full legal name" value={f.full_name} onChange={set('full_name')} required />
          <Input label="PMDC registration number" value={f.license_number} onChange={set('license_number')} required />
          <Select label="Primary specialty" value={f.specialty} onChange={set('specialty')}
            options={SPECIALTIES.map((s) => ({ value: s.value, label: s.label }))} />
          <Select label="Qualification" value={f.degree} onChange={set('degree')}
            options={[{ value: 'MBBS', label: 'MBBS' }, { value: 'BDS', label: 'BDS' }]} />
          <Input label="Medical college / university" value={f.university} onChange={set('university')} required />
          <Input label="Graduation year" type="number" value={f.graduation_year} onChange={set('graduation_year')} required />
        </div>
        <Input label="Postgraduate qualifications" value={f.postgraduate_qualifications} onChange={set('postgraduate_qualifications')}
          hint="Required for any specialty other than General medicine." />
        <div className="grid gap-4 sm:grid-cols-2">
          <Input label="Additional certifications" value={f.additional_certifications} onChange={set('additional_certifications')} />
          <Input label="Additional specialties" value={f.additional_specialties} onChange={set('additional_specialties')} />
        </div>
        {live && (
          <label className="flex min-h-11 cursor-pointer items-start gap-3 text-sm">
            <input type="checkbox" className="mt-0.5 size-5 accent-violet-500" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
            I understand my profile will be hidden until it is rechecked.
          </label>
        )}
        <div className="flex gap-3">
          <Button type="submit" disabled={busy || (live && !confirmed)}>{busy ? 'Saving…' : 'Save credentials'}</Button>
          <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
        </div>
      </form>
    </Card>
  )
}
