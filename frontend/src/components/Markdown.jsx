// Minimal, safe markdown renderer for chat answers: **bold**, *italic*, "- " lists and pipe tables.
// Builds React elements only (no innerHTML), so answers can never inject markup.
const inline = (text) =>
  text.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g).map((part, i) => {
    if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={i} className="font-semibold text-heading">{part.slice(2, -2)}</strong>
    if (/^\*[^*]+\*$/.test(part)) return <em key={i} className="text-muted">{part.slice(1, -1)}</em>
    return part
  })

const cells = (line) => line.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim())

export default function Markdown({ text }) {
  const lines = String(text || '').split('\n')
  const out = []
  for (let n = 0; n < lines.length; n++) {
    const line = lines[n]
    if (line.trim().startsWith('|')) {
      const block = []
      while (n < lines.length && lines[n].trim().startsWith('|')) block.push(lines[n++])
      n--
      const rows = block.filter((l) => !/^\s*\|?[\s:|-]+\|?\s*$/.test(l) || !l.includes('-')).map(cells)
      const [head, ...body] = rows
      out.push(
        <div key={n} className="my-2 overflow-x-auto rounded-lg border border-line">
          <table className="min-w-full divide-y divide-line text-sm">
            <thead className="bg-subtle"><tr>{head.map((h, i) => <th key={i} className="px-3 py-1.5 text-left text-xs font-semibold uppercase tracking-wide text-muted">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-line">{body.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="whitespace-nowrap px-3 py-1.5 text-body">{inline(c)}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      )
    } else if (/^\s*[-•]\s+/.test(line)) {
      out.push(<li key={n} className="ml-5 list-disc text-sm text-body">{inline(line.replace(/^\s*[-•]\s+/, ''))}</li>)
    } else if (line.trim()) {
      out.push(<p key={n} className="text-sm leading-relaxed text-body">{inline(line)}</p>)
    }
  }
  return <div className="space-y-1">{out}</div>
}
