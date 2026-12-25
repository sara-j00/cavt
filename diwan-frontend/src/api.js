const BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5133').replace(/\/$/, '');
export const backendUrl = BASE;

/** Matches the actual RagController.cs contract. No auth header yet: this repo has no auth. */
export async function askRag(question, sessionId, signal) {
  let response;
  try {
    response = await fetch(`${BASE}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, sessionId }),
      signal,
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new Error('Cannot connect to the RAG server. Check its URL, that it is running, and CORS settings.');
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Backend returned HTTP ${response.status}`);
  if (typeof data.answer !== 'string' || !Array.isArray(data.sources)) {
    throw new Error('Unexpected chat response. Expected { answer, sources }.');
  }
  return { answer: data.answer, sources: data.sources.map(s => ({
    source: String(s.source ?? 'Unknown source'),
    preview: String(s.preview ?? ''),
    score: Number.isFinite(Number(s.score)) ? Number(s.score) : null,
  })) };
}

/** Backend supports upload, but upload access must be restricted before production. */
export async function ingestDocument(file) {
  const body = new FormData();
  body.append('file', file);
  let response;
  try { response = await fetch(`${BASE}/api/ingest`, { method: 'POST', body }); }
  catch { throw new Error('Cannot connect to the ingestion endpoint.'); }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Upload failed (${response.status})`);
  return data;
}
