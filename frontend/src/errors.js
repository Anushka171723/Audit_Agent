// Plain-language messages for upload and API failures.
export const ALLOWED_EXT = ['.pdf', '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.webp']
export const MAX_MB = 10

const ext = (name) => (name.includes('.') ? name.slice(name.lastIndexOf('.')).toLowerCase() : '')

/** Check a file in the browser before sending it. Returns a message, or '' when the file looks fine. */
export function checkFile(file, maxMb = MAX_MB) {
  if (!ALLOWED_EXT.includes(ext(file.name))) {
    return `"${file.name}" isn't a supported file type. Upload a PDF or an image (JPG, PNG, TIFF, BMP or WebP).`
  }
  if (file.size === 0) return `"${file.name}" is empty. Choose a different file.`
  if (file.size > maxMb * 1024 * 1024) {
    return `"${file.name}" is too large (${(file.size / 1024 / 1024).toFixed(1)} MB). The limit is ${maxMb} MB per file.`
  }
  return ''
}

/** Turn an API error into something a non-technical person can act on. */
export function friendlyError(error, what = 'complete that') {
  const status = error?.status
  const text = String(error?.message || '')
  if (status === 0 || /cannot reach the api|failed to fetch|networkerror/i.test(text)) {
    return "Can't reach the server. Check that the backend is running, then try again."
  }
  if (status === 415) return "That file type isn't supported. Upload a PDF or an image (JPG, PNG, TIFF, BMP or WebP)."
  if (status === 413) {
    const mb = text.match(/(\d+)\s*MB/i)
    return `That file is too large. The limit is ${mb ? mb[1] : MAX_MB} MB per file.`
  }
  if (status === 400 && /empty/i.test(text)) return 'That file is empty. Choose a different file.'
  if (status === 503 && /unavailable on this deployment/i.test(text)) return text  // hosted: already says what to upload instead
  if (status === 503) return "The text-reading (OCR) engine isn't available on the server. Install Tesseract, then restart the backend."
  if (status === 422 && /doesn't look like an invoice/i.test(text)) return text
  if (status === 422) return "We couldn't read that file. Try a clearer scan, or a different format."
  if (status >= 500) return `Something went wrong on the server and we couldn't ${what}. Please try again.`
  return text || `We couldn't ${what}. Please try again.`
}
