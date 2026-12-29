import type { Flow } from "./types";
import { Badge } from "./Detail";
import { useState } from "react";
export function Insights({
  rows,
  open,
}: {
  rows: Flow[];
  open: (w: Flow) => void;
}) {
  const [percent, toggle] = useState(false);
  const analysed = rows.filter((w) => w.analysis);
  if (!analysed.length) return <p>Waiting for completed analyses.</p>;
  const sentiments = ["Positive", "Mixed", "Negative", "Neutral"];
  const aspects = new Map<string, Flow[]>();
  for (const w of analysed) {
    for (const key of new Set(w.analysis!.attributes.map((a) => a.attribute))) {
      aspects.set(key, [...(aspects.get(key) ?? []), w]);
    }
  }
  return (
    <>
      <h2>Review sentiment</h2>
      <div className="row my-4">
        {sentiments.map((s) => {
          const group = analysed.filter(
            (x) => x.analysis?.overall_sentiment === s,
          );
          return (
            <details key={s} className="grow">
              <summary>
                <Badge text={s} /> {group.length} / {analysed.length}
              </summary>
              {group.map((x) => (
                <button key={x.workflow_id} onClick={() => open(x)}>
                  {x.review.review_id}
                </button>
              ))}
            </details>
          );
        })}
      </div>
      <div className="row spread">
        <h2>Attribute mentions</h2>
        <button onClick={() => toggle(!percent)}>
          {percent ? "Show counts" : "Show share"}
        </button>
      </div>
      <small>
        Based on {analysed.length} analysed reviews. Open a row to see the
        evidence by review.
      </small>
      {[...aspects]
        .sort((a, b) => b[1].length - a[1].length)
        .map(([key, group]) => (
          <details key={key}>
            <summary>
              {key} ·{" "}
              {percent
                ? Math.round((100 * group.length) / analysed.length) + "%"
                : group.length + " / " + analysed.length}
              <progress
                className="block w-full h-2 accent-blue-800"
                aria-label={key}
                max={analysed.length}
                value={group.length}
              />
            </summary>
            <div className="row mt-3">
              {group.map((x) => (
                <button key={x.workflow_id} onClick={() => open(x)}>
                  {x.review.review_id}
                  <Badge
                    text={
                      x.analysis!.attributes.find((a) => a.attribute === key)!
                        .sentiment
                    }
                  />
                </button>
              ))}
            </div>
          </details>
        ))}
      <h2 className="mt-6">Run history</h2>
    </>
  );
}
