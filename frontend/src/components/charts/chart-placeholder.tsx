import { BarChart3 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface ChartPlaceholderProps {
  title: string;
  description: string;
  milestone: string;
}

export function ChartPlaceholder({
  title,
  description,
  milestone,
}: ChartPlaceholderProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <Badge variant="muted">{milestone}</Badge>
      </CardHeader>
      <CardContent>
        <div className="flex h-52 flex-col items-center justify-center rounded-md border border-dashed border-slate-800 bg-slate-950/60 p-6 text-center">
          <BarChart3 className="h-8 w-8 text-slate-600" />
          <p className="mt-3 text-xs font-medium text-slate-300">
            No observed time-series data loaded
          </p>
          <p className="mt-1 max-w-md text-xs text-slate-500">{description}</p>
        </div>
      </CardContent>
    </Card>
  );
}
