import { ModulePlaceholderPage } from "@/components/ui/module-placeholder-page";

export default function ForecastingPage() {
  return (
    <ModulePlaceholderPage
      title="Predictive Forecasting"
      subtitle="Short- and medium-term regional growth projections with explicit uncertainty bands."
      statusLabel="Not initialized"
      milestone="Milestone 5–6"
      scopeNote="Forecasts are strictly separated from measured statistics and historical nowcasts. Forecasting pipelines will be enabled after Milestone 4–5 validation."
      plannedCapabilities={[
        "Short-term and medium-term SEAI & GVA projections",
        "SARIMAX & probabilistic time-series horizons",
        "Regional growth trajectory comparisons",
        "Early-warning economic slowdown indicators",
      ]}
    />
  );
}
