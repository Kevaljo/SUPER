import { Route, Routes } from 'react-router-dom';
import Navbar from './components/Navbar.jsx';
import ProtectedRoute from './components/ProtectedRoute.jsx';
import AdminPage from './pages/AdminPage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import MyDictionaryPage from './pages/MyDictionaryPage.jsx';
import MyGuidesPage from './pages/MyGuidesPage.jsx';
import NotFound from './pages/NotFound.jsx';
import PatientGuide from './pages/PatientGuide.jsx';
import RegisterPage from './pages/RegisterPage.jsx';
import SettingsPage from './pages/SettingsPage.jsx';
import StaffDashboard from './pages/StaffDashboard.jsx';

function Workspace({ children }) {
  return (
    <ProtectedRoute>
      <div className="min-h-screen bg-paper">
        <Navbar />
        <main className="mx-auto max-w-6xl px-4 py-8">{children}</main>
      </div>
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/" element={<Workspace><StaffDashboard /></Workspace>} />
      <Route path="/my-guides" element={<Workspace><MyGuidesPage /></Workspace>} />
      <Route path="/dictionary" element={<Workspace><MyDictionaryPage /></Workspace>} />
      <Route path="/admin" element={<Workspace><AdminPage /></Workspace>} />
      <Route path="/settings" element={<Workspace><SettingsPage /></Workspace>} />
      <Route path="/guide/:id" element={<PatientGuide />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
