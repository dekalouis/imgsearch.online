import { Progress } from "@/components/ui/progress";

interface IndexingProgressProps {
  processed: number;
  total: number;
}

export function IndexingProgress({ processed, total }: IndexingProgressProps) {
  const pct = total > 0 ? Math.round((processed / total) * 100) : 0;

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs text-muted-foreground">
          Scanning photos…
        </p>
        <span className="text-xs tabular-nums text-muted-foreground">
          {processed} / {total > 0 ? total : "?"}
        </span>
      </div>
      <Progress value={pct} className="h-1" />
    </div>
  );
}
