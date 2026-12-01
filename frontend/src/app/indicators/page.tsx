import { ModulePlaceholderPage } from "@/components/ui/module-placeholder-page";

export default function IndicatorsPage() {
  return (
    <ModulePlaceholderPage
      title="Alternative Economic Indicators"
      subtitle="Satellite nighttime radiance, state electricity demand, port cargo volumes, and industrial statistics."
      statusLabel="Not configured"
      milestone="Milestone 2"
      scopeNote="Data ingestion connectors for NASA VIIRS (VNP46A2), Central Electricity Authority (CEA), MoSPI / eSankhyiki, and Ministry of Ports will populate normalized observations here in Milestone 2."
      plannedCapabilities={[
        "NASA VIIRS monthly district-level radiance intensity",
        "CEA state-wise electricity generation and consumption trends",
        "Major and non-major Indian port cargo throughput",
        "MoSPI & RBI official industrial production benchmarks",
      ]}
    />
  );
}
