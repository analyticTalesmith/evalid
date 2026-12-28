import { type FormEvent, type ReactNode, useCallback, useEffect, useState } from "react";
import { api, type AdjudicationItem, type Queue, type RaterCase, type Session } from "./api";

type Mode = { kind: "start" } | { kind: "label"; rater: string } | { kind: "adjudicate" };

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>({ kind: "start" });

  useEffect(() => {
    api.session().then(setSession, (e: Error) => setError(e.message));
  }, []);

  if (error) return <Shell><p role="alert" className="error">{error}</p></Shell>;
  if (!session) return <Shell><p>Loading…</p></Shell>;
  const home = () => setMode({ kind: "start" });
  return (
    <Shell session={session} onHome={mode.kind === "start" ? undefined : home}>
      {mode.kind === "start" && (
        <Start
          session={session}
          onLabel={(rater) => setMode({ kind: "label", rater })}
          onAdjudicate={() => setMode({ kind: "adjudicate" })}
        />
      )}
      {mode.kind === "label" && <Labeller session={session} rater={mode.rater} />}
      {mode.kind === "adjudicate" && <Adjudicator session={session} />}
    </Shell>
  );
}

function Shell(props: { session?: Session; onHome?: () => void; children: ReactNode }) {
  return (
    <>
      <header>
        <h1>Labelling</h1>
        {props.session && (
          <span className="meta">
            {props.session.cases} cases
            {props.session.dimension ? ` · dimension ${props.session.dimension}` : ""}
          </span>
        )}
        {props.onHome && (
          <button type="button" className="link" onClick={props.onHome}>
            Change rater
          </button>
        )}
      </header>
      <main>{props.children}</main>
    </>
  );
}

function Start(props: {
  session: Session;
  onLabel: (rater: string) => void;
  onAdjudicate: () => void;
}) {
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [confirmNew, setConfirmNew] = useState<string | null>(null);
  const start = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const queue = await api.queue(name.trim());
      if (queue.new && confirmNew !== queue.rater) {
        setConfirmNew(queue.rater);
        setError(null);
        return;
      }
      props.onLabel(queue.rater);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <div className="start">
      <form onSubmit={start} className="card">
        <h2>Label cases</h2>
        <p>
          You will see each case on its own, in your own order. You will not see anyone else's
          labels.
        </p>
        <label htmlFor="rater">Your rater name</label>
        <input
          id="rater"
          value={name}
          onChange={(event) => {
            setName(event.target.value);
            setConfirmNew(null);
          }}
          autoComplete="off"
          required
        />
        {confirmNew && (
          <p role="status">
            No labels yet from <strong>{confirmNew}</strong>. If you have labelled before, check
            the spelling; otherwise press the button again to start as a new rater.
          </p>
        )}
        {error && <p role="alert" className="error">{error}</p>}
        <button type="submit" disabled={!name.trim()}>
          {confirmNew ? `Start as new rater ${confirmNew}` : "Start labelling"}
        </button>
      </form>
      <div className="card">
        <h2>Adjudicate</h2>
        <p>
          Compare raters' labels and set the reference label, recorded as rater{" "}
          <code>{props.session.adjudicator}</code>. Do this only after labelling is finished: it
          shows every rater's labels.
        </p>
        <button type="button" onClick={props.onAdjudicate}>
          Open adjudication
        </button>
      </div>
    </div>
  );
}

function Labeller({ session, rater }: { session: Session; rater: string }) {
  const [queue, setQueue] = useState<Queue | null>(null);
  const [index, setIndex] = useState(0);
  const [current, setCurrent] = useState<RaterCase | null>(null);
  const [notes, setNotes] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.queue(rater).then((loaded) => {
      setQueue(loaded);
      const first = loaded.order.findIndex((id) => !(id in loaded.labelled));
      setIndex(first === -1 ? 0 : first);
    }, (e: Error) => setError(e.message));
  }, [rater]);

  const caseId = queue?.order[index];
  useEffect(() => {
    if (!caseId) return;
    setCurrent(null);
    setNotes("");
    api.case(rater, caseId).then((loaded) => {
      setCurrent(loaded);
      setNotes(loaded.notes);
      setError(null);
    }, (e: Error) => setError(e.message));
  }, [rater, caseId]);

  const save = useCallback(
    async (label: string | null) => {
      // Only the case on screen, once it has loaded, and one save at a time: a held or
      // repeated key must never label a case the rater has not seen.
      if (!queue || !caseId || saving || current?.case_id !== caseId) return;
      setSaving(true);
      try {
        const updated = await api.label(rater, caseId, label, notes);
        setQueue(updated);
        setError(null);
        setStatus(label === null ? `Cleared your label on ${caseId}.` : `Saved ${label} for ${caseId}.`);
        if (label !== null) {
          const next = updated.order.findIndex((id, i) => i > index && !(id in updated.labelled));
          const wrap = updated.order.findIndex((id) => !(id in updated.labelled));
          const target = next !== -1 ? next : wrap;
          if (target !== -1) setIndex(target);
          else setCurrent((c) => (c ? { ...c, label, notes } : c));
        } else {
          setCurrent((c) => (c ? { ...c, label: null } : c));
        }
      } catch (e) {
        setError(`${(e as Error).message} Your choice is still on screen; try again.`);
      } finally {
        setSaving(false);
      }
    },
    [queue, caseId, rater, notes, index, saving, current],
  );

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.repeat || event.ctrlKey || event.altKey || event.metaKey) return;
      const target = event.target as HTMLElement;
      if (target.tagName === "TEXTAREA" || target.tagName === "INPUT") return;
      const position = Number.parseInt(event.key, 10);
      if (position >= 1 && position <= session.labels.length) void save(session.labels[position - 1]);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [save, session.labels]);

  if (error && !queue) return <p role="alert" className="error">{error}</p>;
  if (!queue) return <p>Loading…</p>;
  const done = Object.keys(queue.labelled).length;
  const total = queue.order.length;
  return (
    <section aria-labelledby="case-heading">
      <div className="progress">
        <span>
          Rater <strong>{rater}</strong> · labelled {done} of {total}
          {done === total && " · all done"}
        </span>
        <progress value={done} max={total} aria-label="Labelling progress" />
      </div>
      <nav className="pager" aria-label="Cases">
        <button type="button" onClick={() => setIndex(index - 1)} disabled={index === 0}>
          ← Previous
        </button>
        <span>
          Case {index + 1} of {total}
        </span>
        <button type="button" onClick={() => setIndex(index + 1)} disabled={index >= total - 1}>
          Next →
        </button>
      </nav>
      {current ? (
        <article className="card">
          <h2 id="case-heading">
            Case <code>{current.case_id}</code>
            {current.label && <span className="badge">your label: {current.label}</span>}
          </h2>
          <pre className="content">{current.content}</pre>
          <label htmlFor="notes">Notes (optional, saved with your label)</label>
          <textarea id="notes" value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} />
          <div className="labels" role="group" aria-label="Label">
            {session.labels.map((label, i) => (
              <button
                type="button"
                key={label}
                aria-pressed={current.label === label}
                disabled={saving}
                onClick={() => void save(label)}
              >
                <kbd>{i + 1}</kbd> {label}
              </button>
            ))}
            {current.label && (
              <button type="button" className="secondary" onClick={() => void save(null)}>
                Clear my label
              </button>
            )}
          </div>
        </article>
      ) : (
        <p>Loading case…</p>
      )}
      <p role="status" className="status">{status}</p>
      {error && <p role="alert" className="error">{error}</p>}
    </section>
  );
}

function Adjudicator({ session }: { session: Session }) {
  const [items, setItems] = useState<AdjudicationItem[] | null>(null);
  const [showAll, setShowAll] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.adjudication().then((data) => setItems(data.items), (e: Error) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  if (!items) return error ? <p role="alert" className="error">{error}</p> : <p>Loading…</p>;
  const disagreements = items.filter((item) => !item.agreed);
  const open = disagreements.filter((item) => item.reference === null).length;
  const pendingAgreed = items.filter((item) => item.agreed && item.reference === null).length;
  const shown = showAll ? items : disagreements;

  const adopt = async () => {
    try {
      const { adopted } = await api.adoptAgreed();
      setStatus(`Adopted the agreed label as reference for ${adopted} cases.`);
      setError(null);
      load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <section>
      <div className="progress">
        <span>
          {items.length} cases rated by two or more raters · {disagreements.length} disagreements,{" "}
          {open} without a reference · reference rater <code>{session.adjudicator}</code>
        </span>
      </div>
      <div className="toolbar">
        <label>
          <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} />{" "}
          Show agreed cases too
        </label>
        <button type="button" onClick={() => void adopt()} disabled={pendingAgreed === 0}>
          Adopt agreed labels as reference ({pendingAgreed})
        </button>
      </div>
      <p role="status" className="status">{status}</p>
      {error && <p role="alert" className="error">{error}</p>}
      {shown.length === 0 && <p>Nothing to adjudicate here yet.</p>}
      {shown.map((item) => (
        <AdjudicationCard
          key={item.case_id}
          item={item}
          labels={session.labels}
          onSaved={(message) => {
            setStatus(message);
            setError(null);
            load();
          }}
          onError={setError}
        />
      ))}
    </section>
  );
}

function AdjudicationCard(props: {
  item: AdjudicationItem;
  labels: string[];
  onSaved: (message: string) => void;
  onError: (message: string) => void;
}) {
  const { item } = props;
  const [notes, setNotes] = useState(item.reference_notes);
  const set = async (label: string | null) => {
    try {
      await api.reference(item.case_id, label, notes);
      props.onSaved(
        label === null ? `Cleared the reference for ${item.case_id}.` : `Reference for ${item.case_id}: ${label}.`,
      );
    } catch (e) {
      props.onError((e as Error).message);
    }
  };
  return (
    <article className={`card ${item.agreed ? "agreed" : "disagreed"}`}>
      <h2>
        Case <code>{item.case_id}</code>
        <span className="badge">{item.agreed ? "raters agree" : "raters disagree"}</span>
        {item.reference && <span className="badge reference">reference: {item.reference}</span>}
      </h2>
      <pre className="content">{item.content}</pre>
      <table>
        <thead>
          <tr>
            <th scope="col">Rater</th>
            <th scope="col">Label</th>
            <th scope="col">Notes</th>
          </tr>
        </thead>
        <tbody>
          {item.ratings.map((rating) => (
            <tr key={rating.rater}>
              <td>{rating.rater}</td>
              <td>{rating.label}</td>
              <td>{rating.notes}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <label htmlFor={`notes-${item.case_id}`}>Reference notes (optional)</label>
      <textarea
        id={`notes-${item.case_id}`}
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        rows={2}
      />
      <div className="labels" role="group" aria-label={`Reference label for ${item.case_id}`}>
        {props.labels.map((label) => (
          <button
            type="button"
            key={label}
            aria-pressed={item.reference === label}
            onClick={() => void set(label)}
          >
            {label}
          </button>
        ))}
        {item.reference && (
          <button type="button" className="secondary" onClick={() => void set(null)}>
            Clear reference
          </button>
        )}
      </div>
    </article>
  );
}
