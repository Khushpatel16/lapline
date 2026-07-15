import { useEffect, useState } from "react";
import { api, ApiError } from "../api/client";
import { SessionPicker } from "../components/SessionPicker";
import { AsyncBoundary, EmptyState, ErrorState, Loading } from "../components/States";
import { ViewHead } from "../components/ViewHead";
import { StrategyDistribution, PALETTE } from "../charts/StrategyDistribution";
import { useApi } from "../hooks/useApi";
import { compoundColor, fmtDelta, fmtRaceTime } from "../lib/format";
import { useSession } from "../state/SessionContext";
import type { SimulationResponse, StrategyModel, StrategyPlan } from "../api/types";

const raceLike = (code: string) => code === "R" || code === "S";

export function SimulatorView() {
  const { year, event, code, isComplete } = useSession();
  const model = useApi(
    (s) => api.strategyModel(year!, event!, code!, s),
    [year, event, code],
    isComplete,
  );

  return (
    <div className="view">
      <ViewHead eyebrow="What-if lab" title="Monte Carlo strategy simulator">
        A tyre-degradation + fuel model is fitted from the race&apos;s real stint data, then thousands
        of noisy race simulations rank each strategy by expected finishing time.
      </ViewHead>

      <SessionPicker sessionFilter={raceLike} />

      {!isComplete ? (
        <EmptyState title="Pick a race">
          Choose a Race (or Sprint) above — the model needs a full race distance of stint data.
        </EmptyState>
      ) : (
        <AsyncBoundary
          loading={model.loading}
          error={model.error}
          data={model.data}
          onRetry={model.reload}
          loadingLabel="Fitting degradation model…"
          errorHint="Needs enough clean race laps; some sessions won't have a fittable model."
        >
          {(m) => <SimulatorBody model={m} year={year!} event={event!} code={code!} />}
        </AsyncBoundary>
      )}
    </div>
  );
}

function SimulatorBody({
  model,
  year,
  event,
  code,
}: {
  model: StrategyModel;
  year: number;
  event: string;
  code: string;
}) {
  const compounds = model.compounds.map((c) => c.compound);
  const [strategies, setStrategies] = useState<StrategyPlan[]>(() => defaultStrategies(model));
  const [pitLoss, setPitLoss] = useState<number>(model.pit_loss);
  const [lapNoise, setLapNoise] = useState<number>(model.base_lap_noise);
  const [iterations, setIterations] = useState<number>(3000);
  const [seed, setSeed] = useState<number>(42);

  const [result, setResult] = useState<SimulationResponse | null>(null);
  const [resultFingerprint, setResultFingerprint] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runWith(plans: StrategyPlan[], pit: number, noise: number, iters: number, sd: number) {
    setRunning(true);
    setError(null);
    try {
      const res = await api.simulate({
        year,
        event,
        session_code: code,
        strategies: plans,
        iterations: iters,
        seed: sd,
        pit_loss_override: pit,
        lap_noise_override: noise,
      });
      setResult(res);
      setResultFingerprint(scenarioFingerprint(plans, pit, noise, iters, sd));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Simulation failed");
    } finally {
      setRunning(false);
    }
  }

  const run = () => runWith(strategies, pitLoss, lapNoise, iterations, seed);

  useEffect(() => {
    const defs = defaultStrategies(model);
    setStrategies(defs);
    setPitLoss(model.pit_loss);
    setLapNoise(model.base_lap_noise);
      setError(null);
    if (defs.every((s) => lapsUsed(s) === model.total_laps)) {
      void runWith(defs, model.pit_loss, model.base_lap_noise, 3000, 42);
    } else {
      setResult(null);
      setResultFingerprint(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [model]);

  const total = model.total_laps;
  const validity = strategies.map((s) => lapsUsed(s) === total);
  const allValid = validity.every(Boolean) && strategies.length > 0;
  const currentFingerprint = scenarioFingerprint(strategies, pitLoss, lapNoise, iterations, seed);
  const resultIsStale = result != null && resultFingerprint !== currentFingerprint;

  return (
    <>
      <div className="model-card">
        <h3>Fitted model · {model.event_name}</h3>
        <div className="model-grid">
          {model.compounds.map((c) => (
            <div key={c.compound} className="model-compound" style={{ borderColor: compoundColor(c.compound) }}>
              <span className="chip" style={{ background: compoundColor(c.compound), color: "#0a0c10" }}>
                {c.compound}
              </span>
              <span>base {c.base_pace.toFixed(2)}s</span>
              <span>deg +{c.deg_rate.toFixed(3)}s/lap</span>
              <span className="muted">
                n={c.sample_size}
                {c.r_squared != null ? ` · R²=${c.r_squared.toFixed(2)}` : ""}
              </span>
            </div>
          ))}
        </div>
        <p className="muted small">
          Race {total} laps · fuel effect −{model.fuel_effect_per_lap.toFixed(3)}s/lap · auto pit loss{" "}
          {model.pit_loss.toFixed(1)}s
        </p>
      </div>

      <section className="panel">
        <h3>Strategies</h3>
        <div className="panel__body">
          {strategies.map((strat, si) => (
            <StrategyEditor
              key={si}
              strat={strat}
              compounds={compounds}
              total={total}
              valid={validity[si]}
              accent={PALETTE[si % PALETTE.length]}
              onChange={(next) => setStrategies((arr) => arr.map((s, i) => (i === si ? next : s)))}
              onRemove={strategies.length > 1 ? () => setStrategies((arr) => arr.filter((_, i) => i !== si)) : undefined}
              onWhatIf={(kind) => setStrategies((arr) => [...arr, whatIf(strat, kind, compounds)])}
            />
          ))}
          <button
            className="btn btn--ghost"
            onClick={() => setStrategies((arr) => [...arr, blankStrategy(model, arr.length)])}
          >
            + Add strategy
          </button>
        </div>
      </section>

      <section className="panel">
        <h3>Assumptions</h3>
        <div className="panel__body sim-controls">
          <NumField label="Pit loss (s)" value={pitLoss} step={0.5} min={0} onChange={setPitLoss} />
          <NumField label="Lap noise σ (s)" value={lapNoise} step={0.05} min={0} onChange={setLapNoise} />
          <NumField
            label="Iterations"
            value={iterations}
            step={500}
            min={100}
            max={20000}
            onChange={(v) => setIterations(Math.round(v))}
          />
          <NumField label="Seed" value={seed} step={1} onChange={(v) => setSeed(Math.round(v))} />
        </div>
      </section>

      <div className="sim-runbar">
        <span className="live-status">
          {strategies.length} strateg{strategies.length === 1 ? "y" : "ies"} · {total} lap race
        </span>
        {!allValid && <span className="picker__error">Each strategy must total exactly {total} laps.</span>}
        <button className="btn btn--primary" disabled={!allValid || running} onClick={run}>
          {running ? "Simulating…" : `Run ${iterations.toLocaleString()} sims`}
        </button>
      </div>

      {running && <Loading label="Running Monte Carlo simulation…" />}
      {error && <ErrorState message={error} onRetry={run} />}

      {resultIsStale && !running && (
        <div className="stale-result" role="status">
          Assumptions changed since this result was calculated. Run the simulation again before
          comparing the ranking.
        </div>
      )}

      {result && !running && (
        <>
          <section className="panel">
            <h3>Ranking · best: {result.best_strategy}</h3>
            <div className="panel__body panel__body--scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Strategy</th>
                    <th>Stops</th>
                    <th>Plan</th>
                    <th>Expected</th>
                    <th>Δ to best</th>
                    <th>P10–P90</th>
                  </tr>
                </thead>
                <tbody>
                  {result.results.map((r, i) => (
                    <tr key={r.name} className={i === 0 ? "row--best" : ""}>
                      <td className="num">{i + 1}</td>
                      <td>
                        <span className="dot" style={{ background: PALETTE[i % PALETTE.length] }} /> {r.name}
                      </td>
                      <td>{r.stops}</td>
                      <td className="plan-cell">
                        {r.stint_summary.map((st, j) => (
                          <span
                            key={j}
                            className="chip chip--sm"
                            style={{ background: compoundColor(st.compound), color: "#0a0c10" }}
                          >
                            {st.compound[0]}
                            {st.laps}
                          </span>
                        ))}
                      </td>
                      <td className="num">{fmtRaceTime(r.mean_time)}</td>
                      <td className={r.delta_to_best > 0 ? "neg" : "pos"}>
                        {r.delta_to_best === 0 ? "—" : `${fmtDelta(r.delta_to_best, 1)}s`}
                      </td>
                      <td className="muted">
                        {fmtDelta(r.p10 - r.mean_time, 1)} / {fmtDelta(r.p90 - r.mean_time, 1)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel">
            <h3>Finishing-time distributions</h3>
            <div className="panel__body">
              <StrategyDistribution results={result.results} />
            </div>
            <p className="muted small panel__foot">
              {result.iterations.toLocaleString()} iterations · seed {result.seed} · dashed lines mark each
              strategy&apos;s expected (mean) race time.
            </p>
          </section>
        </>
      )}
    </>
  );
}

function lapsUsed(s: StrategyPlan): number {
  return s.stints.reduce((a, st) => a + st.laps, 0);
}

function scenarioFingerprint(
  plans: StrategyPlan[],
  pitLoss: number,
  lapNoise: number,
  iterations: number,
  seed: number,
): string {
  return JSON.stringify({ plans, pitLoss, lapNoise, iterations, seed });
}

function defaultStrategies(model: StrategyModel): StrategyPlan[] {
  const total = model.total_laps || 50;
  const bySpeed = [...model.compounds].sort((a, b) => a.base_pace - b.base_pace).map((c) => c.compound);
  const soft = bySpeed[0] ?? "MEDIUM";
  const hard = bySpeed[bySpeed.length - 1] ?? "HARD";
  const medium = bySpeed[Math.floor(bySpeed.length / 2)] ?? soft;

  const half = Math.round(total / 2);
  const third = Math.round(total / 3);
  return [
    { name: "1-stop", stints: [{ compound: medium, laps: half }, { compound: hard, laps: total - half }] },
    {
      name: "2-stop",
      stints: [
        { compound: soft, laps: third },
        { compound: medium, laps: third },
        { compound: hard, laps: total - 2 * third },
      ],
    },
  ];
}

function blankStrategy(model: StrategyModel, index: number): StrategyPlan {
  const c = model.compounds[0]?.compound ?? "MEDIUM";
  return { name: `Strategy ${index + 1}`, stints: [{ compound: c, laps: model.total_laps || 50 }] };
}

function whatIf(base: StrategyPlan, kind: "earlier" | "hard", compounds: string[]): StrategyPlan {
  const stints = base.stints.map((s) => ({ ...s }));
  if (kind === "earlier" && stints.length >= 2) {
    const shift = Math.min(3, stints[0].laps - 1);
    if (shift <= 0) return { name: `${base.name} copy`, stints };
    stints[0].laps -= shift;
    stints[1].laps += shift;
    return { name: `${base.name} · pit ${shift} earlier`, stints };
  }
  if (kind === "hard") {
    const hard = compounds.includes("HARD") ? "HARD" : compounds[compounds.length - 1];
    stints[0] = { ...stints[0], compound: hard };
    return { name: `${base.name} · start ${hard}`, stints };
  }
  return { name: `${base.name} copy`, stints };
}

function StrategyEditor({
  strat,
  compounds,
  total,
  valid,
  accent,
  onChange,
  onRemove,
  onWhatIf,
}: {
  strat: StrategyPlan;
  compounds: string[];
  total: number;
  valid: boolean;
  accent: string;
  onChange: (s: StrategyPlan) => void;
  onRemove?: () => void;
  onWhatIf: (kind: "earlier" | "hard") => void;
}) {
  const used = lapsUsed(strat);
  const setStint = (i: number, patch: Partial<{ compound: string; laps: number }>) =>
    onChange({ ...strat, stints: strat.stints.map((s, j) => (j === i ? { ...s, ...patch } : s)) });

  return (
    <div className="strat-editor" style={{ borderLeftColor: accent }}>
      <div className="strat-editor__head">
        <input
          className="strat-name"
          value={strat.name}
          onChange={(e) => onChange({ ...strat, name: e.target.value })}
          aria-label="Strategy name"
        />
        <span className={`laps-badge ${valid ? "ok" : "bad"}`}>
          {used}/{total} laps
        </span>
        <div className="strat-editor__actions">
          <button className="btn btn--xs" onClick={() => onWhatIf("earlier")} title="Duplicate, pitting 3 laps earlier">
            what-if: pit earlier
          </button>
          <button className="btn btn--xs" onClick={() => onWhatIf("hard")} title="Duplicate, starting on hards">
            what-if: start hard
          </button>
          {onRemove && (
            <button className="btn btn--xs btn--danger" onClick={onRemove} aria-label="Remove strategy">
              Remove
            </button>
          )}
        </div>
      </div>
      <div className="stint-row">
        {strat.stints.map((st, i) => (
          <div key={i} className="stint-edit" style={{ background: compoundColor(st.compound) + "22" }}>
            <select
              value={st.compound}
              onChange={(e) => setStint(i, { compound: e.target.value })}
              aria-label={`Stint ${i + 1} compound`}
            >
              {compounds.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <input
              type="number"
              min={1}
              max={total}
              value={st.laps}
              onChange={(e) => setStint(i, { laps: Math.max(1, Number(e.target.value) || 1) })}
              aria-label={`Stint ${i + 1} laps`}
            />
            {strat.stints.length > 1 && (
              <button
                className="stint-x"
                onClick={() => onChange({ ...strat, stints: strat.stints.filter((_, j) => j !== i) })}
                aria-label={`Remove stint ${i + 1}`}
              >
                ×
              </button>
            )}
          </div>
        ))}
        <button
          className="btn btn--xs"
          onClick={() =>
            onChange({ ...strat, stints: [...strat.stints, { compound: compounds[0] ?? "MEDIUM", laps: 10 }] })
          }
        >
          + stint
        </button>
      </div>
    </div>
  );
}

function NumField({
  label,
  value,
  step,
  min,
  max,
  onChange,
}: {
  label: string;
  value: number;
  step: number;
  min?: number;
  max?: number;
  onChange: (v: number) => void;
}) {
  return (
    <label className="numfield">
      <span>{label}</span>
      <input
        type="number"
        value={value}
        step={step}
        min={min}
        max={max}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </label>
  );
}
