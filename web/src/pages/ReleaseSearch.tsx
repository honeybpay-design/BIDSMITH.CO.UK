import { useEffect, useState } from 'react';
import { opportunities } from '../lib/api.js';

type Notice = {
  ocid: string; release_id: string; title: string; published_at: string;
  source_url: string; buyer?: string; description?: string; deadline?: string;
};
type Page = { items: Notice[]; has_more: boolean };

export default function ReleaseSearch() {
  const [input, setInput] = useState('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Page | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    setPage(null);
    setFailed(false);
    opportunities.list(query, offset).then(result => {
      if (active) setPage(result);
    }).catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [query, offset]);

  return <main className="mx-auto max-w-5xl px-6 py-16">
    <h1 className="text-4xl font-bold">Find a Tender notices</h1>
    <p className="my-4">Search published releases by title, buyer or identifier.</p>
    <form className="flex flex-wrap gap-3" onSubmit={event => {
      event.preventDefault(); setQuery(input.trim()); setOffset(0);
    }}>
      <input className="rounded border p-2" aria-label="Title, buyer or identifier" maxLength={200}
        value={input} onChange={event => setInput(event.target.value)} />
      <button className="rounded bg-ink px-4 text-paper">Search</button>
    </form>
    <p role="status" className="my-4">{failed ? 'Unable to load the notice register.' :
      !page ? 'Loading notices…' : !page.items.length ? 'No matching notices.' :
      `Showing records ${offset + 1}–${offset + page.items.length}`}</p>
    {page?.items.map(notice => <details className="border-b py-4" key={JSON.stringify([notice.ocid, notice.release_id])}>
      <summary className="cursor-pointer font-semibold">{notice.title}</summary>
      <p>{notice.buyer} · {notice.published_at.slice(0, 10)}</p>
      <p className="py-2 whitespace-pre-line">{notice.description}</p>
      {notice.deadline && <p>Deadline {notice.deadline}</p>}
      <p>{notice.ocid} · {notice.release_id}</p>
      <a className="underline" href={notice.source_url}>View source release package</a>
    </details>)}
    <nav aria-label="Notice pages" className="mt-6 flex gap-6">
      <button disabled={!offset || !page} onClick={() => setOffset(offset - 25)}>Previous</button>
      <button disabled={!page?.has_more} onClick={() => setOffset(offset + 25)}>Next</button>
    </nav>
  </main>;
}
