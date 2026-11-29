import { MotionConfig } from "framer-motion";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppProvider } from "./contexts/AppContext";
import { SocLayout } from "./components/SocLayout";
import { LandingPage } from "./pages/LandingPage";
import { DashboardPage } from "./pages/DashboardPage";
import { MonitorPage } from "./pages/MonitorPage";
import { ClassificationPage } from "./pages/ClassificationPage";
import { ProgressionPage } from "./pages/ProgressionPage";
import { IntelligencePage } from "./pages/IntelligencePage";
import { AlertsPage } from "./pages/AlertsPage";
import { ModelAnalyticsPage } from "./pages/ModelAnalyticsPage";
import { DatasetLabPage } from "./pages/DatasetLabPage";
import { SettingsPage } from "./pages/SettingsPage";

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <AppProvider>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route element={<SocLayout />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/monitor" element={<MonitorPage />} />
            <Route path="/classification" element={<ClassificationPage />} />
            <Route path="/progression" element={<ProgressionPage />} />
            <Route path="/intelligence" element={<IntelligencePage />} />
            <Route path="/alerts" element={<AlertsPage />} />
            <Route path="/analytics" element={<ModelAnalyticsPage />} />
            <Route path="/datasets" element={<DatasetLabPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppProvider>
    </MotionConfig>
  );
}
