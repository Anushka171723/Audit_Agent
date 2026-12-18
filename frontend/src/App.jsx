import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import Chat from './pages/Chat'
import History from './pages/History'
import Inbox from './pages/Inbox'
import InvoiceDetail from './pages/InvoiceDetail'
import Reports from './pages/Reports'
import Upload from './pages/Upload'
import Vendors from './pages/Vendors'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Upload />} />
        <Route path="inbox" element={<Inbox />} />
        <Route path="invoices/:id" element={<InvoiceDetail />} />
        <Route path="vendors" element={<Vendors />} />
        <Route path="history" element={<History />} />
        <Route path="reports" element={<Reports />} />
        <Route path="chat" element={<Chat />} />
        <Route path="*" element={<p className="py-10 text-center text-slate-500">Page not found.</p>} />
      </Route>
    </Routes>
  )
}
