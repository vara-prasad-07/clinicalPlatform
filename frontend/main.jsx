import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Aperture,
  ArrowRight,
  Activity,
  FlaskConical,
  Database,
  ShieldCheck,
  Layers,
  SlidersHorizontal,
  CheckCircle2,
  LockKeyhole,
  Stethoscope,
  Pill,
  CalendarDays,
  ChevronDown,
  Play,
  ArrowUpRight,
} from "lucide-react";
import "./style.css";

const format = (n) => (n == null ? "Suppressed" : n.toLocaleString("en-US"));
const pages = [
  "Study overview",
  "Query builder",
  "Data quality",
  "Safety checks",
];
const icons = [Layers, SlidersHorizontal, Database, ShieldCheck];
const detail = [
  "Follow the study from source data to the final count.",
  "Combine clinical criteria to count distinct patients.",
  "Review how the pipeline handled each source file.",
  "Challenge the pipeline with isolated synthetic records.",
];
async function request(path, body) {
  const res = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (res.status === 403) return null;
  if (!res.ok)
    throw Error(
      res.status === 422
        ? "Check your filters and try again."
        : "Data unavailable. Check the pipeline and API.",
    );
  return res.json();
}

function App() {
  const [page, setPage] = useState(0),
    [data, setData] = useState(),
    [error, setError] = useState("");
  useEffect(() => {
    request("overview")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);
  function go(i) {
    setPage(i);
    window.scrollTo(0, 0);
  }
  const Panel = [Overview, Builder, Quality, Safety][page];
  return (
    <>
      <header>
        <div className="wrap top">
          <strong className="logo">
            <Aperture size={32} />
            CohortLens
          </strong>
          <nav>
            {pages.map((name, i) => {
              const Icon = icons[i];
              return (
                <button
                  key={name}
                  aria-current={page === i ? "page" : undefined}
                  onClick={() => go(i)}
                >
                  <Icon />
                  {name}
                </button>
              );
            })}
          </nav>
          <span className="badge">
            <i />
            {data?.demo ? "Generated demo" : "Synthetic data"}
          </span>
        </div>
      </header>
      <main className="wrap">
        {data?.demo && (
          <aside className="demo-note">
            <FlaskConical />
            <span>
              <strong>Practice dataset</strong> · These results use{" "}
              {format(data.stages[0])} generated patients. The competition study
              runs locally.
            </span>
            <a
              href="https://github.com/vara-prasad-07/clinicalPlatform#study-result"
              target="_blank"
              rel="noreferrer"
            >
              View study results <ArrowUpRight />
            </a>
          </aside>
        )}
        <div className="intro">
          <div>
            <h1>{pages[page]}</h1>
            <p>{detail[page]}</p>
          </div>
          {!page && (
            <button className="primary" onClick={() => go(1)}>
              Edit criteria <ArrowRight />
            </button>
          )}
        </div>
        {data ? (
          <Panel data={data} go={go} />
        ) : (
          <section role="status">
            {error || "Loading study…"}
            {error && <button onClick={() => location.reload()}>Retry</button>}
          </section>
        )}
        <footer>
          <span>
            {data?.demo
              ? "Generated examples · No uploaded patient records"
              : "Coherent Data Set · MITRE · CC BY 4.0"}
          </span>
          <span>
            <LockKeyhole /> Aggregate results only · Minimum 10 patients
          </span>
        </footer>
      </main>
    </>
  );
}

const terms = [
  [Stethoscope, "Type 2 diabetes", "SNOMED 44054006 · Any date"],
  [Pill, "Metformin", "Earliest prescription start"],
  [CalendarDays, "Age 18 or older", "At first metformin use"],
  [FlaskConical, "HbA1c above 5.7%", "LOINC 4548-4 · Later calendar day"],
];
function Overview({ data: { stages: s, quality }, go }) {
  const pct = s[4] && s[3] ? (100 * s[4]) / s[3] : null;
  const rows = quality.every((x) => x.total)
    ? quality.reduce((a, b) => a + b.total, 0)
    : null;
  return (
    <>
      <div className="hero">
        <div>
          <small>QUALIFYING PATIENTS</small>
          <div className="answer">{format(s[4])}</div>
          <div>
            Adults with type 2 diabetes and HbA1c above 5.7% after starting
            metformin.
          </div>
        </div>
        {pct !== null && (
          <div className="share">
            <div className="matrix" aria-hidden>
              {Array.from({ length: 100 }, (_, i) => (
                <b key={i} className={i < Math.round(pct) ? "on" : ""} />
              ))}
            </div>
            <div>
              <strong>{pct.toFixed(1)}%</strong>
              <div>
                of {format(s[3])} eligible
                <br />
                metformin users
              </div>
            </div>
          </div>
        )}
      </div>
      <div className="columns">
        <section>
          <h2>
            <Layers />
            Cohort selection
          </h2>
          <p>Distinct patients remaining after each filter</p>
          <div className="funnel">
            {[
              "All patients",
              "Type 2 diabetes",
              "Prescribed metformin",
              "Adults at first prescription",
              "Later HbA1c > 5.7%",
            ].map((label, i) => (
              <div className="step" key={label}>
                <span>{label}</span>
                <strong>{format(s[i])}</strong>
                <div className="track">
                  {s[i] && s[0] && (
                    <div style={{ width: (100 * s[i]) / s[0] + "%" }} />
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
        <section>
          <h2>
            <SlidersHorizontal />
            Study criteria
          </h2>
          {terms.map(([Icon, label, sub]) => (
            <div className="term" key={label}>
              <em>
                <Icon />
              </em>
              <div>
                <strong>{label}</strong>
                <p>{sub}</p>
              </div>
            </div>
          ))}
        </section>
      </div>
      <button className="source" onClick={() => go(2)}>
        <Database /> {format(rows)} source rows across four files{" "}
        <span>
          View data quality <ArrowUpRight />
        </span>
      </button>
    </>
  );
}

function describe(q, labs) {
  const symbol = { gt: ">", gte: "≥", lt: "<", lte: "≤", eq: "=" };
  return (
    [
      q.diagnosis && "SNOMED " + q.diagnosis,
      q.drug,
      q.age != null && "Age ≥ " + q.age,
      q.lab &&
        (q.lab === "4548-4" ? "HbA1c" : q.lab) +
          " " +
          symbol[q.op] +
          " " +
          (q.threshold ?? "?") +
          " " +
          labs[q.lab],
      q.later && "After first start",
    ]
      .filter(Boolean)
      .join(" · ") || "All patients"
  );
}

function ComparisonResult({ first, second, counts, labs }) {
  return (
    <div className="comparison">
      {[first, second].map((filters, i) => {
        const n = i ? counts?.right : counts?.left;
        return (
          <div key={i}>
            <div className="line">
              <strong>Cohort {i ? "B" : "A"}</strong>
              <b>{n != null ? format(n) + " patients" : ""}</b>
            </div>
            <p>{describe(filters, labs)}</p>
            {n != null && (
              <div className="track">
                <div
                  style={{
                    width:
                      (100 * n) / Math.max(counts.left, counts.right) + "%",
                  }}
                />
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

function Builder({ data }) {
  const [q, setQ] = useState(data.study),
    [first, setFirst] = useState(null),
    [result, setResult] = useState(),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  function update(changes) {
    setQ({ ...q, ...changes });
    setResult(undefined);
    setError("");
  }
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setResult(
        first
          ? await request("compare", { left: first, right: q })
          : ((await request("count", q))?.count ?? null),
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="columns">
      <section>
        <h2>
          <SlidersHorizontal />
          Patient filters
        </h2>
        <form onSubmit={submit}>
          <fieldset disabled={busy}>
            <label>
              Diagnosis · SNOMED
              <input
                placeholder="Any diagnosis"
                pattern="[0-9]+"
                maxLength={18}
                value={q.diagnosis ?? ""}
                onChange={(e) => update({ diagnosis: e.target.value || null })}
              />
            </label>
            <label>
              Medication or active ingredient
              <select
                value={q.drug || ""}
                onChange={(e) =>
                  update({
                    drug: e.target.value || null,
                    ...(!e.target.value ? { age: null, later: false } : {}),
                  })
                }
              >
                <option value="">Any medication</option>
                {data.drugs.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            </label>
            <label>
              Minimum age at first prescription
              <input
                type="number"
                min="0"
                max="120"
                disabled={!q.drug}
                placeholder="Any age"
                value={q.age ?? ""}
                onChange={(e) =>
                  update({
                    age: e.target.value === "" ? null : +e.target.value,
                  })
                }
              />
            </label>
            <label>
              Lab test · code and unit
              <select
                value={q.lab || ""}
                onChange={(e) =>
                  update({
                    lab: e.target.value || null,
                    threshold: null,
                    later: !!e.target.value && q.later,
                  })
                }
              >
                <option value="">Any lab</option>
                {Object.entries(data.labs).map(([k, v]) => (
                  <option key={k} value={k}>
                    {k === "4548-4" ? "HbA1c · " : ""}
                    {k} ({v})
                  </option>
                ))}
              </select>
            </label>
            <div className="pair">
              <label>
                Comparison
                <select
                  disabled={!q.lab}
                  value={q.op}
                  onChange={(e) => update({ op: e.target.value })}
                >
                  {Object.entries({
                    gt: "Above",
                    gte: "At least",
                    lt: "Below",
                    lte: "At most",
                    eq: "Equal to",
                  }).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Threshold
                <input
                  type="number"
                  step="any"
                  required
                  disabled={!q.lab}
                  value={q.threshold ?? ""}
                  onChange={(e) =>
                    update({
                      threshold: e.target.value === "" ? null : +e.target.value,
                    })
                  }
                />
              </label>
            </div>
            <label className="check">
              <input
                type="checkbox"
                disabled={!q.drug || !q.lab}
                checked={q.later}
                onChange={(e) => update({ later: e.target.checked })}
              />{" "}
              Only labs after the first prescription day
            </label>
            <div className="actions">
              <button className="primary">
                {busy ? "Counting…" : first ? "Compare cohorts" : "Run query"}{" "}
                <ArrowRight />
              </button>
              <button type="button" onClick={() => update(data.study)}>
                Reset study
              </button>
              <button
                type="button"
                onClick={() =>
                  update({
                    drug: null,
                    age: null,
                    op: "gt",
                    diagnosis: null,
                    lab: null,
                    threshold: null,
                    later: false,
                  })
                }
              >
                Clear
              </button>
            </div>
          </fieldset>
        </form>
      </section>
      <div>
        <section aria-live="polite">
          <h2>
            <Activity />
            {first ? "Cohort comparison" : "Query result"}
          </h2>
          {first && (
            <ComparisonResult
              first={first}
              second={q}
              counts={result}
              labs={data.labs}
            />
          )}
          {(!first || error || busy || result === null) && (
            <div className="result">
              {error ||
                (busy
                  ? "Counting…"
                  : result === null
                    ? first
                      ? "Comparison withheld"
                      : "Count suppressed"
                    : result === undefined
                      ? "Ready to run"
                      : format(result) + " patients")}
            </div>
          )}
          <p>
            {result === null
              ? first
                ? "One group, overlap or difference is too small to display safely. Choose broader criteria for both groups."
                : "Fewer than 10 patients match. Remove a filter or broaden the age range to protect individual privacy."
              : first
                ? "Edit the filters for B. Cohort A stays fixed until you exit comparison."
                : "Each patient is counted once. All active filters must match."}
          </p>
          <button
            type="button"
            className="pin"
            disabled={busy || Boolean(!first && q.lab && q.threshold == null)}
            onClick={() => {
              setFirst(first ? null : q);
              setResult(undefined);
              setError("");
            }}
          >
            <Layers />
            {first ? "Exit comparison" : "Pin as cohort A"}
          </button>
        </section>
        <section>
          <h2>
            <LockKeyhole />
            Privacy rules
          </h2>
          <p>
            Patient records stay private. Counts below 10 are withheld,
            including zero. Comparisons also withhold small overlaps and
            differences.
          </p>
          <details className="privacy">
            <summary>
              Why hide both totals?
              <ChevronDown />
            </summary>
            <p>
              Suppose a group has 21 patients. A narrower filter leaves 20.
              Subtracting the two results singles out one person. This example
              uses invented numbers.
            </p>
            <p>
              Pair checks apply within one comparison. Separate queries are not
              tracked across sessions.
            </p>
          </details>
        </section>
      </div>
    </div>
  );
}

function sum(values) {
  return values.some((x) => x == null)
    ? null
    : values.reduce((a, b) => a + b, 0);
}

function Lineage({ data }) {
  const [step, select] = useState(0);
  const { quality, stages } = data;
  const total = sum(quality.map((f) => f.total));
  const kept = sum(quality.map((f) => f.kept));
  const removed = sum(quality.flatMap((f) => Object.values(f.rejected)));
  const rule = (name) =>
    sum(
      quality.map((f) => (f.changes[name] === undefined ? 0 : f.changes[name])),
    );
  const steps = [
    [
      Database,
      "Source rows",
      total,
      "Four linked files",
      "Each input row has a source file and row position. Patient keys connect diagnoses, prescriptions and observations during processing.",
    ],
    [
      SlidersHorizontal,
      "Rows excluded",
      removed,
      "Every exclusion has a reason",
      "The pipeline sets aside invalid records, repeated events, text results and incompatible units. Expand a file below for the breakdown.",
    ],
    [
      ShieldCheck,
      "Rows retained",
      kept,
      "Cleaned and pseudonymized",
      `Invalid prescription stops cleared · ${format(rule("Invalid stop cleared"))}. Lab units standardized · ${format(rule("Unit standardized"))}. Separate events retained after dates were simplified · ${format(rule("Separate events retained"))}.`,
    ],
    [
      Layers,
      "Study patients",
      stages[4],
      "From records to people",
      "The study counts each patient once. It checks age at the first metformin start and requires a qualifying lab on a later calendar day.",
    ],
  ];
  return (
    <section className="lineage">
      <h2>
        <Activity />
        Data lineage
      </h2>
      <div className="flow">
        {steps.map(([Icon, label, value], i) => (
          <button
            key={label}
            aria-pressed={step === i}
            onClick={() => select(i)}
          >
            <span>
              <Icon />
              {label}
            </span>
            <strong>{format(value)}</strong>
          </button>
        ))}
      </div>
      <div className="explain" aria-live="polite">
        <strong>{steps[step][3]}</strong>
        <p>{steps[step][4]}</p>
      </div>
    </section>
  );
}

function Quality({ data }) {
  return (
    <>
      <Lineage data={data} />
      <section>
        <h2>
          <Database />
          Source files
        </h2>
        <p>
          Expand a file to see why rows changed or were excluded. A row can have
          multiple changes. Events with different encounters or timestamps stay
          separate even when their displayed dates match.
        </p>
        {data.quality.map((f) => (
          <details key={f.name}>
            <summary>
              <strong>{f.name}.csv</strong>
              <span>{format(f.total)} read</span>
              <span>{format(f.kept)} kept</span>
              <ChevronDown />
            </summary>
            <div className="pair">
              {[
                ["Removed", f.rejected],
                ["Processing rules", f.changes],
              ].map(([label, items]) => (
                <div key={label}>
                  <h3>{label}</h3>
                  {Object.keys(items).length ? (
                    Object.entries(items).map(([k, n]) => (
                      <p className="line" key={k}>
                        {k}
                        <strong>{format(n)}</strong>
                      </p>
                    ))
                  ) : (
                    <p>None</p>
                  )}
                </div>
              ))}
            </div>
          </details>
        ))}
      </section>
    </>
  );
}
const checks = [
  "Incompatible unit",
  "Invalid event date",
  "Unknown patient",
  "Duplicate event",
  "Small cohort",
];
const cases = [
  "HbA1c reported in mg instead of %",
  "February 30 as a lab date",
  "Diagnosis without a matching patient",
  "Repeated lab event",
  "Query with fewer than 10 matches",
];
function Safety() {
  const [state, set] = useState(null);
  async function run() {
    set("busy");
    try {
      set(await request("checks", {}));
    } catch {
      set("error");
    }
  }
  return (
    <section>
      <h2>
        <ShieldCheck />
        Validation sandbox
      </h2>
      <p>
        Run the same pipeline on a temporary dataset. The study database stays
        unchanged.
      </p>
      {cases.map((name, i) => {
        const ok =
          typeof state === "object" && state ? state[checks[i]] : undefined;
        return (
          <div className="scenario" key={name}>
            <span>{name}</span>
            <strong>
              {ok === undefined ? (
                "Pending"
              ) : ok ? (
                <>
                  <CheckCircle2 />
                  {i === 4 ? "Suppressed" : "Rejected"}
                </>
              ) : (
                "Failed"
              )}
            </strong>
          </div>
        );
      })}
      <button className="primary" disabled={state === "busy"} onClick={run}>
        <Play />
        {state === "busy" ? "Running…" : "Run checks"}
      </button>
      {state === "error" && <p>Could not reach the API. Try again.</p>}
    </section>
  );
}
createRoot(document.getElementById("root")).render(<App />);
