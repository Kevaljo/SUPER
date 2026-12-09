import { Route, Routes } from 'react-router-dom';
import StaffDashboard from './pages/StaffDashboard.jsx';
import PatientGuide from './pages/PatientGuide.jsx';
import NotFound from './pages/NotFound.jsx';

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<StaffDashboard />} />
      <Route path="/guide/:id" element={<PatientGuide />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
