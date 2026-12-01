import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function MethodologyPage() {
  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 border-b border-slate-800/80 pb-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-slate-100">
            Methodology & Statistical Governance
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Documentation of data provenance, SEAI formulation, nowcasting
            assumptions, and evaluation rigor.
          </p>
        </div>
        <Badge variant="info" className="w-fit font-mono">
          Living Specification
        </Badge>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>1. Data Provenance & Integrity</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs leading-relaxed text-slate-300">
            <p>
              Every record stored in SHADOWGDP distinguishes raw source files,
              normalized observations, engineered features, and model estimates.
            </p>
            <p className="text-slate-400">
              Official GDP/GVA benchmarks are never fabricated or linearly
              interpolated from annual figures to manufacture monthly ground
              truth.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>2. Shadow Economic Activity Index (SEAI)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs leading-relaxed text-slate-300">
            <p className="font-mono text-sky-300">
              SEAI(r, t) = 100 × Σ(wᵢ × zᵢ(r, t))
            </p>
            <p className="text-slate-400">
              Experimental composite index over normalized, seasonally adjusted
              regional signals zᵢ (VIIRS radiance, electricity, port cargo,
              industrial output). Weights will be evaluated empirically in
              Milestone 4.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>3. Backtesting & Vintage Discipline</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs leading-relaxed text-slate-300">
            <p>
              All predictive models are evaluated exclusively with rolling-origin
              or expanding-window time-series validation using as-of release
              vintages to prevent look-ahead bias.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>4. Uncertainty & Causal Discipline</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs leading-relaxed text-slate-300">
            <p>
              Estimates include calibrated prediction or credible intervals, and
              causal claims require explicit quasi-experimental designs (DiD,
              ITS, synthetic controls) rather than raw correlation.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
