import { Route, Routes } from 'react-router-dom'
import AuthProvider, { GuestOnly, RequireAuth } from './components/AuthProvider'
import Login from './pages/Login'
import Register from './pages/Register'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Chat from './pages/Chat'
import History from './pages/History'
import Inbox from './pages/Inbox'
import InvoiceDetail from './pages/InvoiceDetail'
import Reports from './pages/Reports'
import Upload from './pages/Upload'
import Vendors from './pages/Vendors'

export default function App() {
  return (
    <AuthProvider>
    <Routes>
      <Route element={<GuestOnly />}>
        <Route path="login" element={<Login />} />
        <Route path="register" element={<Register />} />
      </Route>
      <Route element={<RequireAuth />}>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="upload" element={<Upload />} />
        <Route path="inbox" element={<Inbox />} />
        <Route path="invoices/:id" element={<InvoiceDetail />} />
        <Route path="vendors" element={<Vendors />} />
        <Route path="history" element={<History />} />
        <Route path="reports" element={<Reports />} />
        <Route path="chat" element={<Chat />} />
        <Route path="*" element={<p className="py-10 text-center text-muted">Page not found.</p>} />
      </Route>
      </Route>
    </Routes>
    </AuthProvider>
  )
}
