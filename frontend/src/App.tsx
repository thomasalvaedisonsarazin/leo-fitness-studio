import { lazy, Suspense, type ReactNode } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';

import { AppShell } from './components/AppShell';
import { useAuth } from './context/AuthContext';
import KioskPage from './pages/KioskPage';
import LoginPage from './pages/LoginPage';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const MembersPage = lazy(() => import('./pages/MembersPage'));
const MemberFormPage = lazy(() => import('./pages/MemberFormPage'));
const MemberDetailPage = lazy(() => import('./pages/MemberDetailPage'));
const AttendancePage = lazy(() => import('./pages/AttendancePage'));
const PlansPage = lazy(() => import('./pages/PlansPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const StaffPage = lazy(() => import('./pages/StaffPage'));
const DevicesPage = lazy(() => import('./pages/DevicesPage'));
const ProfilePage = lazy(() => import('./pages/ProfilePage'));

function RequireStaff({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return null;
  // No staff session: the laptop belongs to the entrance screen.
  return user ? <>{children}</> : <Navigate to="/kiosk" replace />;
}

function RequireAdmin({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return user?.role === 'admin' ? <>{children}</> : <Navigate to="/dashboard" replace />;
}

export default function App() {
  return (
    <Suspense fallback={null}>
      <Routes>
        <Route path="/" element={<Navigate to="/kiosk" replace />} />
        <Route path="/kiosk" element={<KioskPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route
          element={
            <RequireStaff>
              <AppShell />
            </RequireStaff>
          }
        >
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/members" element={<MembersPage />} />
          <Route path="/members/new" element={<MemberFormPage />} />
          <Route path="/members/:id" element={<MemberDetailPage />} />
          <Route path="/members/:id/edit" element={<MemberFormPage />} />
          <Route path="/attendance" element={<AttendancePage />} />
          <Route path="/plans" element={<PlansPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/staff" element={<RequireAdmin><StaffPage /></RequireAdmin>} />
          <Route path="/devices" element={<RequireAdmin><DevicesPage /></RequireAdmin>} />
        </Route>
        <Route path="*" element={<Navigate to="/kiosk" replace />} />
      </Routes>
    </Suspense>
  );
}
