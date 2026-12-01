import { ModulePlaceholderPage } from "@/components/ui/module-placeholder-page";

export default function NowcastingPage() {
  return (
    <ModulePlaceholderPage
      title="GDP & GVA Nowcasting"
      subtitle="Current-period national GDP, state GSDP, and sectoral GVA estimation using monthly alternative signals."
      statusLabel="Not available"
      milestone="Milestone 5"
      scopeNote="Nowcasting models require historical aligned observations and strict as-of vintage tracking (no look-ahead bias or artificial monthly GDP interpolation). Model training begins in Milestone 5."
      plannedCapabilities={[
        "Ridge, Elastic Net & Dynamic Factor Models (DFM)",
        "Gradient-boosted & Bayesian regression ensembles",
        "Rolling-origin & expanding-window backtest evaluation",
        "Calibrated prediction & credible intervals",
      ]}
    />
  );
}
