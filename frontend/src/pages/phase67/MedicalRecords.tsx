import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { FormError } from '@/components/ui/FormError'
import { Input } from '@/components/ui/Input'
import { Select } from '@/components/ui/Select'
import { ApiError } from '@/services/apiClient'
import { deleteRecord, downloadRecord, listMyRecords, uploadRecord } from '@/services/phase67'
import { RECORD_TYPES, type MedicalRecord, type RecordType } from '@/types/phase67'
import { formatDateTime } from '@/utils/format'

export function formatSize(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.ceil(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export function RecordList({
  records,
  onDelete,
}: {
  records: MedicalRecord[]
  onDelete?: (record: MedicalRecord) => void
}) {
  const label = Object.fromEntries(RECORD_TYPES.map((t) => [t.value, t.label]))

  if (records.length === 0) {
    return <p className="text-sm text-ink-600">No records uploaded.</p>
  }

  return (
    <ul className="divide-y divide-ink-300/40">
      {records.map((record) => (
        <li key={record.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
          <div>
            <p className="font-medium">{record.title}</p>
            <p className="text-xs text-ink-600">
              {label[record.record_type]}, {record.original_filename},{' '}
              {formatSize(record.size_bytes)}, {formatDateTime(record.created_at)}
            </p>
          </div>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => void downloadRecord(record)}>
              Download
            </Button>
            {onDelete && (
              <Button variant="secondary" onClick={() => onDelete(record)}>
                Delete
              </Button>
            )}
          </div>
        </li>
      ))}
    </ul>
  )
}

export function MedicalRecords() {
  const queryClient = useQueryClient()
  const [title, setTitle] = useState('')
  const [recordType, setRecordType] = useState<RecordType>('lab_report')
  const [file, setFile] = useState<File | null>(null)
  const [inputKey, setInputKey] = useState(0)

  const { data, isLoading } = useQuery({ queryKey: ['records'], queryFn: listMyRecords })

  const upload = useMutation({
    mutationFn: () => uploadRecord(title, recordType, file!),
    onSuccess: () => {
      setTitle('')
      setFile(null)
      setInputKey((k) => k + 1)
      void queryClient.invalidateQueries({ queryKey: ['records'] })
    },
  })

  const remove = useMutation({
    mutationFn: (record: MedicalRecord) => deleteRecord(record.id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['records'] }),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (file && title.trim()) upload.mutate()
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Medical records</h1>
        <p className="mt-1 max-w-2xl text-sm text-ink-600">
          Upload reports and prescriptions to share with doctors you have an appointment with. No
          other doctor can see them. PDF, PNG or JPEG, up to 4 MB.
        </p>
      </div>

      <Card className="max-w-xl">
        <form onSubmit={submit} className="space-y-4">
          <FormError
            message={
              upload.error instanceof ApiError
                ? upload.error.message
                : upload.error
                  ? 'Upload failed.'
                  : null
            }
          />
          <Input label="Title" value={title} onChange={(e) => setTitle(e.target.value)} required />
          <Select
            label="Type"
            options={RECORD_TYPES}
            value={recordType}
            onChange={(e) => setRecordType(e.target.value as RecordType)}
          />
          <div className="space-y-1">
            <label htmlFor="file" className="block text-sm font-medium">
              File
            </label>
            <input
              key={inputKey}
              id="file"
              type="file"
              accept="application/pdf,image/png,image/jpeg"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="field"
              required
            />
          </div>
          <Button type="submit" disabled={!file || !title.trim() || upload.isPending}>
            {upload.isPending ? 'Uploading…' : 'Upload'}
          </Button>
        </form>
      </Card>

      <Card>
        <h2 className="mb-2 text-lg font-medium">Your records</h2>
        {isLoading ? (
          <p className="text-sm text-ink-600">Loading…</p>
        ) : (
          <RecordList records={data ?? []} onDelete={(r) => remove.mutate(r)} />
        )}
      </Card>
    </div>
  )
}
