import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  ClipboardCheck,
  Activity,
  ChartNoAxesCombined,
  Plus,
  LogOut,
  FlaskConical,
} from "lucide-react";
import { Detail, Badge } from "./Detail";
import { Insights } from "./Insights";
import type { Flow, Session, Profile } from "./types";
import "./style.css";
let token = "";
async function api<T>(
  path: string,
  data?: object,
  method = data ? "POST" : "GET",
  key = crypto.randomUUID(),
): Promise<T> {
  const res = await fetch("/v1" + path, {
    method,
    headers: {
      ...(data instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      "X-CSRF-Token": token,
      "Idempotency-Key": key,
    },
    body:
      data instanceof FormData
        ? data
        : data
          ? JSON.stringify({ schema_version: "1.0", ...data })
          : undefined,
  });
  const x = await res.json();
  if (!res.ok) {
    if (res.status === 401 && token) location.reload();
    throw Error(
      (x.error?.message ?? "Service unavailable") +
        " · " +
        (x.error?.trace_id ?? res.status),
    );
  }
  return x;
}
type UploadRow = {
  row: number;
  review?: { review_id: string; review_text: string };
  error?: string;
  key: ReturnType<typeof crypto.randomUUID>;
  result?: string;
};
function Import({ store, done }: { store: string; done: () => void }) {
  const [items, set] = useState<UploadRow[]>([]),
    [busy, wait] = useState(false),
    [message, show] = useState("");
  const valid = items.filter((i) => i.review && !i.result);
  async function inspect(file: File) {
    wait(true);
    set([]);
    show("");
    try {
      const data = new FormData();
      data.append("file", file);
      const x = await api<{ headers: string[]; items: UploadRow[] }>(
        "/preview?store_id=" + store,
        data,
      );
      set(x.items.map((i) => ({ ...i, key: crypto.randomUUID() })));
      show(x.headers.join(" · "));
    } catch (e) {
      show(String(e));
    } finally {
      wait(false);
    }
  }
  async function submit() {
    wait(true);
    for (const row of valid) {
      let result = "",
        error = "";
      try {
        await api(
          "/workflows",
          { operation: "analyse", review: row.review },
          "POST",
          row.key,
        );
        result = "Submitted";
      } catch (e) {
        error = String(e);
      }
      set((old) =>
        old.map((i) => (i.key === row.key ? { ...i, error, result } : i)),
      );
    }
    wait(false);
    done();
  }
  return (
    <details>
      <summary>Import Excel instead</summary>
      <small>
        First sheet · Up to 20 synthetic rows · Use text for IDs and match the
        selected store.
      </small>
      <label>
        Preview workbook
        <input
          type="file"
          accept=".xlsx"
          disabled={busy}
          onChange={(e) => {
            if (e.target.files?.[0]) inspect(e.target.files[0]);
          }}
        />
      </label>
      <div role="status">{busy ? "Processing…" : message}</div>
      {items.length > 0 && (
        <>
          <b>
            {valid.length} ready · Duplicate IDs{" "}
            {items.filter((i) => i.error === "Duplicate ID").length} ·{" "}
            {
              items.filter((i) => !i.review && i.error !== "Duplicate ID")
                .length
            }{" "}
            invalid · {items.filter((i) => i.result).length} submitted
          </b>
          {items.map((i) => (
            <p key={i.key}>
              Row {i.row} · {i.review?.review_id} {i.review?.review_text}{" "}
              {i.error || i.result}
            </p>
          ))}
          <button
            type="button"
            disabled={!valid.length || busy}
            onClick={submit}
          >
            {valid.some((i) => i.error)
              ? "Retry failed submissions"
              : "Analyse valid rows"}
          </button>
        </>
      )}
    </details>
  );
}
function App() {
  const [user, set] = useState<Session>(),
    [error, fail] = useState(""),
    [ready, init] = useState(false);
  function enter(x: Session) {
    token = x.csrf_token;
    set(x);
  }
  useEffect(() => {
    api<Session>("/session")
      .then(enter)
      .catch(() => {})
      .finally(() => init(true));
  }, []);
  if (!ready) return <p role="status">Opening workspace…</p>;
  if (user) return <Shell user={user} />;
  return (
    <main className="login panel">
      <h1>
        <img src="/reputeai.svg" width="36" height="36" alt="" /> ReputeAI
      </h1>
      <p>Sign in to your reputation workspace.</p>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            enter(
              await api(
                "/session",
                Object.fromEntries(new FormData(e.currentTarget)),
              ),
            );
          } catch (e) {
            fail(String(e));
          }
        }}
      >
        <label>
          Username
          <input required name="username" autoComplete="username" />
        </label>
        <label>
          Password
          <input
            required
            type="password"
            name="password"
            autoComplete="current-password"
          />
        </label>
        <button className="primary w-full">Sign in</button>
      </form>
      <p role="alert">{error}</p>
      <small>Sandbox · Synthetic reviews only</small>
    </main>
  );
}
const tabs = ["Overview", "Approvals", "Quality", "Activity"];
const icons = [LayoutDashboard, ClipboardCheck, ChartNoAxesCombined, Activity];
function Shell({ user }: { user: Session }) {
  const [store, select] = useState(user.stores[0]),
    [tab, go] = useState(0),
    [services, update] = useState<Record<string, string>>({});
  useEffect(() => {
    function check() {
      api<{ services: Record<string, string> }>("/health")
        .then((x) => update(x.services))
        .catch(() => update({ REVIEWLENS: "Unknown", REPLYGUARD: "Unknown" }));
    }
    check();
    const t = setInterval(check, 20000);
    return () => clearInterval(t);
  }, []);
  return (
    <>
      <a className="skip" href="#main">
        Skip to reviews
      </a>
      <aside>
        <h1>
          <img src="/reputeai.svg" width="36" height="36" alt="" /> ReputeAI
        </h1>
        <nav>
          {tabs.map((t, i) => {
            const Icon = icons[i];
            return (
              <button
                key={t}
                aria-current={tab === i ? "page" : undefined}
                onClick={() => go(i)}
              >
                <Icon />
                {t}
              </button>
            );
          })}
        </nav>
        <footer>
          <b>Agent availability</b>
          {["ReviewLens", "ReplyGuard"].map((n) => (
            <div key={n}>
              <span style={{display:"inline-flex",alignItems:"center",gap:6}}><img src={n === "ReplyGuard" ? "/replyguard.svg" : "/reviewlens.svg"} width="20" height="20" alt="" />{n}</span> <Badge text={services[n.toUpperCase()] ?? "Checking"} />
            </div>
          ))}
        </footer>
      </aside>
      <header>
        <select
          aria-label="Brand and store"
          value={store}
          onChange={(e) => {
            select(e.target.value);
            go(0);
          }}
        >
          {user.stores.map((s) => (
            <option key={s} value={s}>
              Cedar · {s === "s1" ? "East" : "West"}
            </option>
          ))}
        </select>
        <span className="grow" />
        <b className="row">
          <FlaskConical /> Sandbox
        </b>
        <button
          aria-label="Sign out"
          onClick={() =>
            api("/session", undefined, "DELETE").then(() => location.reload())
          }
        >
          <span className="hidden sm:inline">{user.actor}</span>
          <LogOut />
        </button>
      </header>
      <Workspace key={store} store={store} tab={tab} go={go} />
    </>
  );
}
function Workspace({
  store,
  tab,
  go,
}: {
  store: string;
  tab: number;
  go: (n: number) => void;
}) {
  const [profile, setProfile] = useState<Profile>(),
    [rows, setRows] = useState<Flow[]>(),
    [error, fail] = useState(""),
    [offline, warn] = useState(""),
    [selected, choose] = useState(""),
    [adding, add] = useState(false),
    [busy, wait] = useState(false),
    [query, search] = useState(""),
    [from, since] = useState(""),
    [until, to] = useState(""),
    [seq, refresh] = useState(0);
  useEffect(() => {
    let active = true;
    async function load() {
      try {
        let cursor: number | null = 0;
        const all: Flow[] = [];
        while (cursor != null) {
          const page: { items: Flow[]; next_cursor: number | null } = await api(
            "/workflows?store_id=" + store + "&cursor=" + cursor,
          );
          all.push(...page.items);
          cursor = page.next_cursor;
        }
        if (active) {
          setRows(all);
          warn("");
        }
      } catch {
        if (active) warn("History unavailable. Retrying…");
      }
    }
    load();
    api<Profile>("/profile?store_id=" + store)
      .then((x) => {
        if (active) setProfile(x);
      })
      .catch((e) => {
        if (active) {
          setProfile(undefined);
          fail(String(e));
        }
      });
    const t = setInterval(load, 3000);
    return () => {
      active = false;
      clearInterval(t);
    };
  }, [store, seq]);
  const filtered = (rows ?? []).filter((w) => {
    const d = w.review.review_date || w.created;
    return (
      (!from || d >= from) &&
      (!until || d.slice(0, 10) <= until) &&
      [
        w.review.review_id,
        w.review.review_text,
        w.status,
        w.analysis?.overall_sentiment,
        ...(w.analysis?.attributes.map((x) => x.attribute) ?? []),
      ]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase())
    );
  });
  const pending = filtered.filter((w) => w.status === "awaiting_approval");
  const list = tab === 1 ? pending : filtered,
    w = list.find((x) => x.workflow_id === selected) ?? list[0];
  const open = (x: Flow) => {
    choose(x.workflow_id);
    go(0);
    add(false);
  };
  async function act(path: string, data: object) {
    wait(true);
    fail("");
    try {
      const x = await api<Flow>(path, data);
      setRows((old) => [
        x,
        ...(old ?? []).filter((y) => y.workflow_id !== x.workflow_id),
      ]);
      if (adding) {
        search("");
        since("");
        to("");
      }
      open(x);
    } catch (e) {
      fail(String(e));
    } finally {
      wait(false);
      refresh((n) => n + 1);
    }
  }
  return (
    <main id="main">
      <div className="row spread">
        <h1>{tabs[tab]}</h1>
        <button
          className="primary"
          disabled={busy || !profile}
          onClick={() => {
            add(true);
            go(0);
            fail("");
          }}
        >
          <Plus /> New review
        </button>
      </div>
      <small>
        {profile
          ? "Profile " +
            profile.business.config_version +
            " · Taxonomy " +
            profile.taxonomy_version +
            " · Policy " +
            profile.policy_version
          : "Waiting for compatible profiles"}{" "}
        · Synthetic workspace
      </small>
      {(error || offline) && (
        <div className="warn" role="alert">
          {error} {offline}
          <button
            onClick={() => {
              fail("");
              refresh((n) => n + 1);
            }}
          >
            Refresh
          </button>
        </div>
      )}
      {adding && tab === 0 ? (
        <form
          className="panel mt-6"
          onSubmit={(e) => {
            e.preventDefault();
            const data = Object.fromEntries(new FormData(e.currentTarget));
            act("/workflows", {
              operation: "analyse",
              review: {
                ...data,
                business: profile?.business,
                source: "manual",
                star_rating: Number(data.star_rating) || null,
                review_date: data.review_date || null,
              },
            });
          }}
        >
          <h2>Analyse a synthetic review</h2>
          <Import store={store} done={() => refresh((n) => n + 1)} />
          <div className="row">
            <label>
              Review ID
              <input name="review_id" required maxLength={128} />
            </label>
            <label>
              Rating (optional)
              <select name="star_rating">
                {["", 1, 2, 3, 4, 5].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
            <label>
              Review date (optional)
              <input type="date" name="review_date" />
            </label>
          </div>
          <label>
            Review text
            <textarea rows={6} name="review_text" maxLength={1500} required />
          </label>
          <div className="row">
            <button disabled={busy || !profile} className="primary">
              Analyse review
            </button>
            <button type="button" onClick={() => add(false)}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <>
          <div className="filters row">
            <label className="grow">
              Find reviews
              <input
                type="search"
                placeholder="Search ID, text, sentiment or attribute"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
            </label>
            <label>
              From
              <input
                type="date"
                value={from}
                onChange={(e) => since(e.target.value)}
              />
            </label>
            <label>
              Through
              <input
                type="date"
                value={until}
                onChange={(e) => to(e.target.value)}
              />
            </label>
          </div>
          {!rows ? (
            <p role="status">Loading workflows…</p>
          ) : (
            <>
              <div className="metrics summary">
                {[
                  ["Reviews", filtered.length],
                  ["Awaiting approval", pending.length],
                  [
                    "Needs attention",
                    filtered.filter((x) =>
                      ["blocked", "failed"].includes(x.status),
                    ).length,
                  ],
                  [
                    "Simulated",
                    filtered.filter((x) => x.status === "simulated").length,
                  ],
                ].map(([k, v]) => (
                  <div key={k}>
                    <small>{k}</small>
                    <strong>{v}</strong>
                  </div>
                ))}
              </div>
              {!list.length ? (
                <section className="panel">
                  <h2>
                    {rows.length ? "No matching reviews" : "No reviews yet"}
                  </h2>
                  <p>
                    {rows.length
                      ? "Adjust the filters or open Overview."
                      : "Add a synthetic review to start an analysis."}
                  </p>
                </section>
              ) : tab >= 2 ? (
                <div className="panel">
                  {tab === 2 && <Insights rows={list} open={open} />}
                  {list.map((x) => (
                    <section key={x.workflow_id}>
                      <button onClick={() => open(x)}>
                        {x.review.review_id}
                        <Badge text={x.status} />
                      </button>
                      <small>
                        Run {x.trace_id} · {x.review.source} · Sandbox
                      </small>
                      {tab === 2 ? (
                        <p>
                          {x.analysis?.overall_sentiment} ·{" "}
                          {x.analysis?.provenance.model_id} ·{" "}
                          {x.analysis?.attributes.length ?? "—"} attributes ·{" "}
                          {x.reply
                            ? "Guardrails " +
                              x.reply.guardrail_status +
                              " · Similarity " +
                              x.reply.uniqueness.decision
                            : "No response"}
                        </p>
                      ) : (
                        x.steps.map((step, i) => (
                          <p key={i}>
                            {step.updated_at} · {step.name} · {step.status} ·{" "}
                            {step.error} {step.job_id}
                          </p>
                        ))
                      )}
                    </section>
                  ))}
                </div>
              ) : (
                <div className="split">
                  <div className="panel queue">
                    <h2>Review queue</h2>
                    {list.map((x) => (
                      <button
                        key={x.workflow_id}
                        aria-pressed={w === x}
                        onClick={() => choose(x.workflow_id)}
                      >
                        <b>{x.review.review_id}</b>
                        <span className="line-clamp-2">
                          {x.review.review_text}
                        </span>
                        <Badge text={x.status} />
                      </button>
                    ))}
                  </div>
                  <div>
                    <div className="sr-only" role="status">
                      {w.status}
                    </div>
                    <Detail
                      key={w.workflow_id + "-" + w.reply?.revision}
                      w={w}
                      busy={busy}
                      act={act}
                    />
                  </div>
                </div>
              )}
            </>
          )}
        </>
      )}
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
