export async function api(path, body, method) {
  const form = body instanceof FormData;
  const res = await fetch(path, {
    method: method || (body ? "POST" : "GET"),
    headers: body && !form ? { "content-type": "application/json" } : {},
    body: form ? body : body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (res.ok) return data;
  let detail = data?.detail;
  if (Array.isArray(detail)) detail = detail.map((d) => (typeof d === "string" ? d : `${(d.loc || []).slice(1).join(".")}: ${d.msg}`)).join("; ");
  throw new Error(detail || `Request failed (${res.status})`);
}
