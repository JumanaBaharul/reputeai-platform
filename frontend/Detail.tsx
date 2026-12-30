import { useState } from "react";
import { Download } from "lucide-react";
import type { Flow } from "./types";
export function Badge({ text }: { text: string }) {
  return <span className={"badge " + text}>● {text.replaceAll("_", " ")}</span>;
}
export function Detail({
  w,
  act,
  busy,
}: {
  w: Flow;
  act: (path: string, data: object) => void;
  busy: boolean;
}) {
  const [index, pick] = useState(-1),
    [draft, setDraft] = useState<string>(),
    [reason, explain] = useState("");
  const { analysis: a, review: r, reply: y, status, profile: p } = w,
    u = y?.uniqueness,
    s = w.steps.at(-1)!;
  const spans = a?.attributes[index]?.evidence ?? [],
    chars = Array.from(r.review_text);
  const cuts = [
    ...new Set([0, ...spans.flatMap((x) => [x.start, x.end]), chars.length]),
  ].sort((a, b) => a - b);
  const send = (path: string, body = {}) =>
    act("/workflows/" + w.workflow_id + "/" + path, {
      expected_version: w.version,
      ...body,
    });
  const decide = (decision: string) =>
    send("decisions", { revision: y?.revision, decision, reason });
  const editable = [
    "awaiting_approval",
    "approved",
    "blocked",
    "rejected",
  ].includes(status);
  const changed = draft !== undefined && draft !== y?.generated_response;
  return (
    <article className="panel">
      <div className="row spread">
        <strong>{r.review_id}</strong>
        <Badge text={status} />
      </div>
      <small>
        {r.source} · {r.review_date || "Undated"} ·{" "}
        {r.star_rating ? r.star_rating + " / 5 stars" : "Unrated"} ·{" "}
        {p.business.business_name} · {p.business.business_category} · Location{" "}
        {p.business.gbp_location_id}
      </small>
      <blockquote dir="auto" lang={a?.language}>
        {cuts.slice(1).map((end, i) => {
          const str = chars.slice(cuts[i], end).join("");
          return spans.some((e) => e.start <= cuts[i] && e.end >= end) ? (
            <mark key={end}>{str}</mark>
          ) : (
            str
          );
        })}
      </blockquote>
      {[
        "analysing",
        "generating",
        "validating",
        "publishing",
        "deciding",
        "retrying",
      ].includes(status) && (
        <p role="status">
          {s.name} · {s.status.replaceAll("_", " ")} · Saved automatically. You
          can return to this review later.
        </p>
      )}
      {s.error && (
        <div className="warn" role="alert">
          {s.error === "DAILY_LIMIT"
            ? "Agent daily limit reached. Work remains queued."
            : s.error}{" "}
          · Dispatch {s.attempt} · Trace {w.trace_id}
          {s.next_attempt && (
            <p>
              Agent retry scheduled for{" "}
              {new Date(s.next_attempt).toLocaleString()}
            </p>
          )}
          {status === "failed" && s.retryable && s.attempt < 6 ? (
            <button onClick={() => send("resume")} disabled={busy}>
              Resume checkpoint
            </button>
          ) : (
            status === "failed" && (
              <p>Check the owning service before continuing.</p>
            )
          )}
        </div>
      )}
      {a && (
        <section>
          <div className="row spread">
            <h2>
              <img src="/reviewlens.svg" width="24" height="24" alt="" /> ReviewLens AI
            </h2>
            <Badge text={a.overall_sentiment} />
          </div>
          <p>{a.ai_analysis}</p>
          <small>
            {a.language} ·{" "}
            {a.overall_confidence == null
              ? "Confidence unavailable"
              : "Model estimate · uncalibrated " + a.overall_confidence}{" "}
            {a.uncertainty_reasons.length > 0 &&
              " · " + a.uncertainty_reasons.join(", ")}
          </small>
          <div className="aspects">
            {a.attributes.map((x, i) => (
              <button
                key={i}
                aria-pressed={index === i}
                onClick={() => pick(i === index ? -1 : i)}
              >
                <span>
                  {x.attribute} <small>· {x.mention}</small>
                </span>
                <Badge text={x.sentiment} />
                {index === i && (
                  <span className="basis-full">
                    {x.evidence.map((e) => "“" + e.quote + "”").join(" · ")}
                    <br />
                    {x.customer_feedback} {x.recommended_improvement_area}
                  </span>
                )}
              </button>
            ))}
          </div>
          <small>
            Analysis {a.revision ?? "—"} · {a.provenance.model_id} ·{" "}
            {a.provenance.prompt_version}
          </small>
          {status === "analysed" && (
            <button
              className="primary mt-4"
              disabled={busy}
              onClick={() => send("resume")}
            >
              Generate response
            </button>
          )}
        </section>
      )}
      {y && u && (
        <section>
          <div className="row spread">
            <h2>
              <img src="/replyguard.svg" width="24" height="24" alt="" /> ReplyGuard AI
            </h2>
            <Badge text={y.approval_status} />
          </div>
          <small>
            Revision {y.revision} · {y.response_language} ·{" "}
            {y.contextual_relevance} · {y.provenance.model_id} ·{" "}
            {y.provenance.prompt_version}
          </small>
          <label>
            Response
            <textarea
              dir="auto"
              lang={y.response_language}
              rows={4}
              value={draft ?? y.generated_response ?? ""}
              readOnly={!editable || busy}
              onChange={(e) => setDraft(e.target.value)}
            />
          </label>
          <div className="row">
            <Badge text={y.guardrail_status} />
            <b>Guardrails</b>
            <Badge text={u.decision} />
            <b>Uniqueness</b>
          </div>
          <p>
            {u.compared_count === 0
              ? "No prior replies"
              : u.compared_count + " comparisons"}{" "}
            · {u.attempts} {u.attempts === 1 ? "attempt" : "attempts"} · Lexical
            repetition {u.lexical ? "detected" : "clear"}
          </p>
          <div className="metrics">
            {[
              ["Store", u.store_max],
              ["Other stores", u.other_store_max],
              ["Threshold", u.threshold],
            ].map(([k, v]) => (
              <div key={k}>
                <small>{k}</small>
                <strong>{typeof v === "number" ? v.toFixed(5) : "—"}</strong>
              </div>
            ))}
          </div>
          <small>
            Cosine similarity · lower is more distinct · {u.embedding_model}
          </small>
          {(y.manual_review_reason || y.reason_codes.length > 0) && (
            <div className="warn">
              {y.manual_review_reason || y.reason_codes.join(" · ")}
              {y.reason_codes.includes("SPECIALIST") && (
                <p>A specialist must review this case before approval.</p>
              )}
            </div>
          )}
          {y.timeline?.length ? (
            <details>
              <summary>Validation attempts</summary>
              {y.timeline.map((t) => (
                <p key={t.attempts}>
                  Attempt {t.attempts} · {t.decision} ·{" "}
                  {t.issues.join(", ") || "No flags"} · Store{" "}
                  {t.store_max?.toFixed(5) ?? "—"} · Other stores{" "}
                  {t.other_store_max?.toFixed(5) ?? "—"}
                </p>
              ))}
            </details>
          ) : null}
          {status === "blocked" && (
            <p>
              Approval is unavailable. Edit the response and validate it again,
              or reject this revision.
            </p>
          )}
          {w.history.length > 0 && (
            <details>
              <summary>Previous snapshots</summary>
              {w.history.map((h, i) => (
                <p key={i}>
                  v{h.revision} · {h.approval_status} ·{" "}
                  {h.generated_response || "Text withheld by ReplyGuard"}
                  <br />
                  {h.guardrail_status} · {h.reason_codes.join(" · ")} ·{" "}
                  {h.uniqueness.attempts}{" "}
                  {h.uniqueness.attempts === 1 ? "attempt" : "attempts"} · Store{" "}
                  {h.uniqueness.store_max?.toFixed(5) ?? "—"} · Other stores{" "}
                  {h.uniqueness.other_store_max?.toFixed(5) ?? "—"}
                </p>
              ))}
            </details>
          )}
          {editable && (
            <fieldset disabled={busy}>
              <label>
                Reason for edit or decision
                <input
                  value={reason}
                  onChange={(e) => explain(e.target.value)}
                  maxLength={1500}
                />
              </label>
              {changed ? (
                <>
                  <small>Saving resets approval and reruns validation.</small>
                  <button
                    disabled={!draft?.trim() || !reason.trim()}
                    onClick={() =>
                      send("revisions", {
                        revision: y.revision,
                        text: draft,
                        reason,
                      })
                    }
                  >
                    Save and validate
                  </button>
                </>
              ) : status === "approved" ? (
                <button
                  className="primary"
                  onClick={() => {
                    if (
                      confirm(
                        "Simulate publishing to " +
                          p.business.business_name +
                          " (sandbox only)?\n\n" +
                          y.generated_response,
                      )
                    )
                      send("publish", {
                        revision: y.revision,
                        mode: "sandbox",
                      });
                  }}
                >
                  Simulate publishing
                </button>
              ) : (
                y.approval_status === "Pending" && (
                  <div className="row">
                    <button
                      disabled={
                        !reason.trim() || status !== "awaiting_approval"
                      }
                      className="primary"
                      onClick={() => decide("Approved")}
                    >
                      Approve revision
                    </button>
                    <button
                      disabled={!reason.trim()}
                      onClick={() => decide("Rejected")}
                    >
                      Reject
                    </button>
                  </div>
                )
              )}
            </fieldset>
          )}
          {status === "simulated" && (
            <p className="notice">
              Simulation succeeded · Google publishing remains Pending.
            </p>
          )}
        </section>
      )}
      <section>
        <details>
          <summary>Trace &amp; checkpoints</summary>
          <small>
            {w.trace_id} · Profile {p.business.config_version} · Taxonomy{" "}
            {p.taxonomy_version} · Policy {p.policy_version}
          </small>
          {w.steps.map((x, i) => (
            <p key={i}>
              {x.name} · {x.status} · {x.updated_at}
              <br />
              {x.job_id}
            </p>
          ))}
        </details>
        {a && (
          <a href={"/v1/workflows/" + w.workflow_id + "/export"}>
            <Download /> Download Excel {y ? "workbooks" : "analysis"} (.zip)
          </a>
        )}
      </section>
    </article>
  );
}
