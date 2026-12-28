// Thin client for the local labelling API (DR-0017). Changes carry the tool's header.

export type Session = {
  labels: string[];
  dimension: string | null;
  adjudicator: string;
  cases: number;
};
export type Queue = {
  rater: string;
  order: string[];
  labelled: Record<string, string>;
  new: boolean;
};
export type RaterCase = {
  case_id: string;
  content: string;
  label: string | null;
  notes: string;
};
export type HumanRating = { rater: string; label: string; notes: string };
export type AdjudicationItem = {
  case_id: string;
  content: string;
  case_type: string | null;
  ratings: HumanRating[];
  agreed: boolean;
  reference: string | null;
  reference_notes: string;
};

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET") headers["X-Evalid"] = "label";
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const data = (await response.json()) as { detail?: unknown };
      if (typeof data.detail === "string") detail = data.detail;
    } catch {
      // keep the status line
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

const query = (values: Record<string, string>) => new URLSearchParams(values).toString();

export const api = {
  session: () => call<Session>("/api/session"),
  queue: (rater: string) => call<Queue>(`/api/queue?${query({ rater })}`),
  case: (rater: string, caseId: string) =>
    call<RaterCase>(`/api/case?${query({ rater, case_id: caseId })}`),
  label: (rater: string, caseId: string, label: string | null, notes: string) =>
    call<Queue>("/api/label", "PUT", { rater, case_id: caseId, label, notes }),
  adjudication: () => call<{ items: AdjudicationItem[] }>("/api/adjudication"),
  reference: (caseId: string, label: string | null, notes: string) =>
    call<{ case_id: string; reference: string | null }>("/api/reference", "PUT", {
      case_id: caseId,
      label,
      notes,
    }),
  adoptAgreed: () => call<{ adopted: number }>("/api/adopt-agreed", "POST"),
};
