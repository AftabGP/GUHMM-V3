import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { EconomicsPanel } from "@/components/education/economics-panel";
import { useScenarioLibrary, useRunScenario, usePipelineJobs } from "@/hooks/use-scenarios";

const SEVERITY_COLORS: Record<string, string> = {
  low: "bg-green-500/10 text-green-400",
  medium: "bg-yellow-500/10 text-yellow-400",
  high: "bg-orange-500/10 text-orange-400",
  extreme: "bg-red-500/10 text-red-400",
};

const VERDICT_COLORS: Record<string, string> = {
  pass: "bg-green-500/10 text-green-400",
  partial: "bg-yellow-500/10 text-yellow-400",
  fail: "bg-red-500/10 text-red-400",
  error: "bg-red-500/10 text-red-400",
  pending: "bg-muted text-muted-foreground",
};

export function ScenariosPage() {
  const navigate = useNavigate();
  const [severity, setSeverity] = useState<string>("");
  const [search, setSearch] = useState("");
  const [replications, setReplications] = useState(100);

  const { data: scenarios, isLoading } = useScenarioLibrary(
    severity ? { severity } : undefined,
  );
  const { data: jobs } = usePipelineJobs();
  const runMutation = useRunScenario();

  const filtered = scenarios?.filter(
    (s) =>
      !search ||
      s.name.toLowerCase().includes(search.toLowerCase()) ||
      s.id.toLowerCase().includes(search.toLowerCase()),
  );

  const handleRun = (scenarioId: string) => {
    runMutation.mutate(
      { scenario_id: scenarioId, replications },
      {
        onSuccess: (result) => {
          navigate(`/scenarios/${result.job_id}`);
        },
      },
    );
  };

  return (
    <ChapterWrapper chapterPath="/scenarios">

      {/* Controls */}
      <div className="flex items-center gap-4">
        <Input
          placeholder="Search scenarios..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="max-w-xs"
        />
        <Select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="w-40"
        >
          <option value="">All Severity</option>
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
          <option value="extreme">Extreme</option>
        </Select>
        <div className="flex items-center gap-2 ml-auto">
          <label className="text-sm text-muted-foreground">Replications:</label>
          <Input
            type="number"
            min={1}
            max={10000}
            value={replications}
            onChange={(e) => setReplications(Number(e.target.value))}
            className="w-24"
          />
        </div>
      </div>

      {/* Recent Jobs */}
      {jobs && jobs.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Recent Pipeline Jobs</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {jobs.slice(0, 5).map((job) => (
                <button
                  key={job.job_id}
                  onClick={() => navigate(`/scenarios/${job.job_id}`)}
                  className="flex w-full items-center justify-between rounded-md border px-3 py-2 text-sm hover:bg-muted transition-colors text-left"
                >
                  <span className="font-medium">{job.scenario_name}</span>
                  <div className="flex items-center gap-2">
                    <Badge className={VERDICT_COLORS[job.overall_verdict] ?? ""}>
                      {job.overall_verdict}
                    </Badge>
                    <span className="text-xs text-muted-foreground">
                      {job.wall_clock_seconds.toFixed(1)}s
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Scenario Library */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-48" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered?.map((s) => (
            <Card key={s.id} className="flex flex-col">
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between">
                  <CardTitle className="text-sm">{s.name}</CardTitle>
                  <Badge className={SEVERITY_COLORS[s.severity] ?? ""}>
                    {s.severity}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="flex-1 flex flex-col gap-3">
                <p className="text-xs text-muted-foreground line-clamp-2">
                  {s.description}
                </p>
                <div className="flex items-center gap-4 text-xs text-muted-foreground">
                  <span>{s.date_range[0]} - {s.date_range[1]}</span>
                  <span>{s.region}</span>
                </div>
                <div className="flex items-center gap-4 text-xs">
                  <span>
                    <span className="text-muted-foreground">Pillars:</span>{" "}
                    {s.pillars_tested}
                  </span>
                  <span>
                    <span className="text-muted-foreground">Criteria:</span>{" "}
                    {s.acceptance_criteria_count}
                  </span>
                </div>
                <button
                  onClick={() => handleRun(s.id)}
                  disabled={runMutation.isPending}
                  className="mt-auto rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50 transition-colors"
                >
                  {runMutation.isPending ? "Running..." : "Run Scenario"}
                </button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {filtered?.length === 0 && !isLoading && (
        <p className="text-center text-muted-foreground py-8">
          No scenarios match your filters.
        </p>
      )}

      <EconomicsPanel
        content="Reinhart and Rogoff (2009) documented that financial crises follow recurring patterns across centuries and continents. GUHMM tests whether its institutional architecture can reproduce 23 such episodes from first principles -- not by fitting parameters to match historical data, but by asking whether the structural features of the monetary system generate crisis dynamics that resemble observed outcomes."
        citation="Reinhart, C.M. & Rogoff, K.S. (2009), This Time Is Different: Eight Centuries of Financial Folly, Princeton University Press."
      />
    </ChapterWrapper>
  );
}
