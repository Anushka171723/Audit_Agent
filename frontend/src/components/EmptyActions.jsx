import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { friendlyError } from '../errors'
import Icon from './Icon'
import { Button } from './ui'
import { useToast } from './toastContext'

/** "Upload invoice" + "Load sample data" buttons for empty states. onLoaded runs after the samples are in. */
export default function EmptyActions({ onLoaded }) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const load = async () => {
    setBusy(true)
    try {
      const res = await api.loadSamples()
      if (res?.already_loaded) toast.info('Sample data is already loaded', 'Open the review queue to see it.')
      else toast.success('Sample data loaded', '10 fictional invoices were audited. They are labelled Sample.')
      onLoaded?.()
    } catch (e) { toast.error("Couldn't load the sample data", friendlyError(e, 'load the sample data')) } finally { setBusy(false) }
  }
  return (
    <div className="flex flex-wrap justify-center gap-2">
      <Link to="/upload"><Button variant="primary"><Icon name="upload" className="h-4 w-4" />Upload invoice</Button></Link>
      <Button onClick={load} disabled={busy}><Icon name="sparkles" className="h-4 w-4" />{busy ? 'Loading…' : 'Load sample data'}</Button>
    </div>
  )
}
