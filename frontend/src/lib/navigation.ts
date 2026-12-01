export interface NavItem {
  label: string;
  href: string;
  description: string;
  milestone: string;
}

export const NAV_ITEMS: NavItem[] = [
  {
    label: "Overview",
    href: "/dashboard",
    description: "Platform status & intelligence summary",
    milestone: "M1",
  },
  {
    label: "Economic Map",
    href: "/map",
    description: "India & Tamil Nadu spatial intelligence",
    milestone: "M3",
  },
  {
    label: "Geospatial Intelligence",
    href: "/geospatial-intelligence",
    description: "Boundaries, VIIRS & engineered features",
    milestone: "M3",
  },
  {
    label: "Indicators",
    href: "/indicators",
    description: "VIIRS lights, electricity, shipping & IIP",
    milestone: "M2",
  },
  {
    label: "Nowcasting",
    href: "/nowcasting",
    description: "GDP & GVA current-period estimation",
    milestone: "M5",
  },
  {
    label: "Forecasting",
    href: "/forecasting",
    description: "Regional growth projections & intervals",
    milestone: "M5",
  },
  {
    label: "Anomaly Detection",
    href: "/anomalies",
    description: "Regional divergence & signal shocks",
    milestone: "M6",
  },
  {
    label: "Data Observatory",
    href: "/data-observatory",
    description: "Data Pulse ingestion & telemetry",
    milestone: "M7",
  },
  {
    label: "Methodology",
    href: "/methodology",
    description: "Formulations, assumptions & validation",
    milestone: "M4–8",
  },
  {
    label: "Settings",
    href: "/settings",
    description: "Environment & connectivity diagnostics",
    milestone: "M1",
  },
];
