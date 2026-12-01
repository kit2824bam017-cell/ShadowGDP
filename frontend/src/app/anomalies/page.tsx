import { ModulePlaceholderPage } from "@/components/ui/module-placeholder-page";

export default function AnomaliesPage() {
  return (
    <ModulePlaceholderPage
      title="Economic Anomaly Detection"
      subtitle="Statistical and ML detection of regional shocks, signal divergence, and unusual activity."
      statusLabel="Not initialized"
      milestone="Milestone 6"
      scopeNote="Anomaly detection combines Isolation Forest, change-point detection, and residual analysis while accounting for non-economic confounders (outages, weather, cloud cover, holidays)."
      plannedCapabilities={[
        "Nighttime-light vs. electricity consumption divergence alerts",
        "Sudden regional slowdown or expansion change-points",
        "Port freight & industrial shock attribution",
        "Explainable anomaly scorecards with evidence & model version",
      ]}
    />
  );
}
