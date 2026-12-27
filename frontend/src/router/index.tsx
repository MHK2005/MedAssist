import { createBrowserRouter } from 'react-router-dom'

import { DashboardLayout } from '@/layouts/DashboardLayout'
import { PublicLayout } from '@/layouts/PublicLayout'
import { About } from '@/pages/About'
import { AiDiagnosis } from '@/pages/AiDiagnosis'
import { DiagnosisHistory } from '@/pages/DiagnosisHistory'
import { DoctorApplication } from '@/pages/DoctorApplication'
import { DoctorAppointments } from '@/pages/DoctorAppointments'
import { ForgotPassword, ResetPassword, VerifyEmail } from '@/pages/AccountLinks'
import { DoctorAvailability } from '@/pages/DoctorAvailability'
import { DoctorDashboard } from '@/pages/DoctorDashboard'
import { DoctorDetail } from '@/pages/DoctorDetail'
import { DoctorLogin } from '@/pages/DoctorLogin'
import { DoctorProfile } from '@/pages/DoctorProfile'
import { DoctorRegister } from '@/pages/DoctorRegister'
import { FindDoctors } from '@/pages/FindDoctors'
import { Home } from '@/pages/Home'
import { Login } from '@/pages/Login'
import { NotFound } from '@/pages/NotFound'
import { PatientAppointments } from '@/pages/PatientAppointments'
import { PatientDashboard } from '@/pages/PatientDashboard'
import { Register } from '@/pages/Register'
import { AdminDashboard } from '@/pages/phase67/AdminDashboard'
import { AppointmentAssessment } from '@/pages/phase67/AppointmentAssessment'
import { MedicalRecords } from '@/pages/phase67/MedicalRecords'
import { PatientRecordsForDoctor } from '@/pages/phase67/PatientRecordsForDoctor'
import { VideoRoom } from '@/pages/phase67/VideoRoom'
import { ProtectedRoute } from '@/router/ProtectedRoute'
import { Role } from '@/types'

const patientLinks = [
  { to: '/patient/dashboard', label: 'Overview' },
  { to: '/patient/appointments', label: 'Appointments' },
  { to: '/patient/diagnosis-history', label: 'Assessment history' },
  { to: '/patient/records', label: 'Medical records' },
]

const doctorLinks = [
  { to: '/doctor/dashboard', label: 'Overview' },
  { to: '/doctor/profile', label: 'My profile' },
  { to: '/doctor/appointments', label: 'Appointments' },
  { to: '/doctor/availability', label: 'Availability' },
  { to: '/doctor/application', label: 'Verification status' },
]

const adminLinks = [{ to: '/admin/dashboard', label: 'Overview' }]

export const router = createBrowserRouter([
  {
    element: <PublicLayout />,
    children: [
      { path: '/', element: <Home /> },
      { path: '/about', element: <About /> },
      { path: '/login', element: <Login /> },
      { path: '/register', element: <Register /> },
      { path: '/doctor/register', element: <DoctorRegister /> },
      { path: '/doctor/login', element: <DoctorLogin /> },
      { path: '/forgot-password', element: <ForgotPassword /> },
      { path: '/reset-password', element: <ResetPassword /> },
      { path: '/verify-email', element: <VerifyEmail /> },
      { path: '/find-doctors', element: <FindDoctors /> },
      { path: '/doctors/:doctorId', element: <DoctorDetail /> },
      { path: '/ai-diagnosis', element: <AiDiagnosis /> },
      { path: '*', element: <NotFound /> },
    ],
  },
  {
    element: <ProtectedRoute allow={[Role.Patient]} />,
    children: [
      {
        path: '/patient',
        element: <DashboardLayout links={patientLinks} />,
        children: [
          { path: 'dashboard', element: <PatientDashboard /> },
          { path: 'appointments', element: <PatientAppointments /> },
          { path: 'diagnosis-history', element: <DiagnosisHistory /> },
          { path: 'records', element: <MedicalRecords /> },
          { path: 'consultation/:appointmentId', element: <VideoRoom /> },
        ],
      },
    ],
  },
  {
    element: <ProtectedRoute allow={[Role.Doctor]} />,
    children: [
      {
        path: '/doctor',
        element: <DashboardLayout links={doctorLinks} />,
        children: [
          { path: 'dashboard', element: <DoctorDashboard /> },
          { path: 'application', element: <DoctorApplication /> },
          { path: 'profile', element: <DoctorProfile /> },
          { path: 'appointments', element: <DoctorAppointments /> },
          { path: 'appointments/:appointmentId/assessment', element: <AppointmentAssessment /> },
          { path: 'availability', element: <DoctorAvailability /> },
          { path: 'patients/:patientId/records', element: <PatientRecordsForDoctor /> },
          { path: 'consultation/:appointmentId', element: <VideoRoom /> },
        ],
      },
    ],
  },
  {
    element: <ProtectedRoute allow={[Role.Admin]} />,
    children: [
      {
        path: '/admin',
        element: <DashboardLayout links={adminLinks} />,
        children: [{ path: 'dashboard', element: <AdminDashboard /> }],
      },
    ],
  },
])
