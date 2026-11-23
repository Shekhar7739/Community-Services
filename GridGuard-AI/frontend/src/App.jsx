import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import Alerts from './pages/Alerts'
import Analytics from './pages/Analytics'
import Batteries from './pages/Batteries'
import CommunityImpact from './pages/CommunityImpact'
import Dashboard from './pages/Dashboard'
import EdgeComputing from './pages/EdgeComputing'
import Faults from './pages/Faults'
import LiveMonitoring from './pages/LiveMonitoring'
import Maintenance from './pages/Maintenance'
import Predictions from './pages/Predictions'

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/monitoring" element={<LiveMonitoring />} />
        <Route path="/batteries" element={<Batteries />} />
        <Route path="/predictions" element={<Predictions />} />
        <Route path="/faults" element={<Faults />} />
        <Route path="/maintenance" element={<Maintenance />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/edge" element={<EdgeComputing />} />
        <Route path="/impact" element={<CommunityImpact />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
