import { BrowserRouter, Routes, Route } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RootLayout } from "@/components/layout/root-layout";
import { DashboardPage } from "@/pages/dashboard";
import { RunsPage } from "@/pages/runs";
import { RunDetailPage } from "@/pages/run-detail";
import { OntologyPage } from "@/pages/ontology";
import { InstitutionDetailPage } from "@/pages/institution-detail";
import { ParametersPage } from "@/pages/parameters";
import { ParameterDetailPage } from "@/pages/parameter-detail";
import { LegalPage } from "@/pages/legal";
import { LegalDetailPage } from "@/pages/legal-detail";
import { NetworkPage } from "@/pages/network";
import { RiskDashboardPage } from "@/pages/risk-dashboard";
import { SimulationLabPage } from "@/pages/simulation-lab";
import { ScenariosPage } from "@/pages/scenarios";
import { ScenarioResultsPage } from "@/pages/scenario-results";
import { ValidationDashboardPage } from "@/pages/validation-dashboard";
import { HistoricalAccuracyPage } from "@/pages/historical-accuracy";
import { LiveDashboardPage } from "@/pages/live-dashboard";
import { CountryDetailPage } from "@/pages/country-detail";
import { EarlyWarningMLPage } from "@/pages/early-warning-ml";
import { OpportunitiesPage } from "@/pages/opportunities";
import { GlossaryPage } from "@/pages/glossary";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<RootLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="runs" element={<RunsPage />} />
            <Route path="runs/:runId" element={<RunDetailPage />} />
            <Route path="ontology" element={<OntologyPage />} />
            <Route path="ontology/institutions/:id" element={<InstitutionDetailPage />} />
            <Route path="ontology/parameters" element={<ParametersPage />} />
            <Route path="ontology/parameters/:id" element={<ParameterDetailPage />} />
            <Route path="legal" element={<LegalPage />} />
            <Route path="legal/:id" element={<LegalDetailPage />} />
            <Route path="network" element={<NetworkPage />} />
            <Route path="risk" element={<RiskDashboardPage />} />
            <Route path="simulation" element={<SimulationLabPage />} />
            <Route path="scenarios" element={<ScenariosPage />} />
            <Route path="scenarios/:jobId" element={<ScenarioResultsPage />} />
            <Route path="validation" element={<ValidationDashboardPage />} />
            <Route path="accuracy" element={<HistoricalAccuracyPage />} />
            <Route path="monitoring" element={<LiveDashboardPage />} />
            <Route path="monitoring/:countryCode" element={<CountryDetailPage />} />
            <Route path="early-warning-ml" element={<EarlyWarningMLPage />} />
            <Route path="opportunities" element={<OpportunitiesPage />} />
            <Route path="glossary" element={<GlossaryPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
