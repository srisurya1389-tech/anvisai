import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { RequireAuth } from "./components/RequireAuth";
import { LoadingState } from "./components/ui";
import Landing from "./pages/Landing";
import { Login, Register } from "./pages/Auth";
import Dashboard from "./pages/Dashboard";
import Browse from "./pages/Browse";
import MyReports from "./pages/MyReports";
import Claims from "./pages/Claims";
import Notifications from "./pages/Notifications";
import { useAuth } from "./auth";

const ReportForm = lazy(() => import("./pages/ReportForm"));
const ReportDetail = lazy(() => import("./pages/ReportDetail"));
const MatchResults = lazy(() => import("./pages/MatchResults"));
const MatchDetail = lazy(() => import("./pages/MatchDetail"));
const ClaimDetail = lazy(() => import("./pages/ClaimDetail"));
const Verify = lazy(() => import("./pages/Verify"));
const Recovery = lazy(() => import("./pages/Recovery"));
const Profile = lazy(() => import("./pages/Profile"));
const Settings = lazy(() => import("./pages/Settings"));
const Admin = lazy(() => import("./pages/Admin"));
const AdminItems = lazy(() => import("./pages/AdminItems"));
const AgentTimeline = lazy(() => import("./pages/AgentTimeline"));
const Evaluation = lazy(() => import("./pages/Evaluation"));

function Protected({ children, roles }: { children: React.ReactNode; roles?: ("owner" | "finder" | "admin")[] }) {
  return (
    <RequireAuth roles={roles}>
      <Layout>
        <Suspense fallback={<LoadingState label="Loading view…" />}>{children}</Suspense>
      </Layout>
    </RequireAuth>
  );
}

export default function App() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/" element={user ? <Protected><Dashboard /></Protected> : <Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/app" element={<Protected><Dashboard /></Protected>} />
      <Route path="/app/report/:kind" element={<Protected roles={["owner", "finder"]}><ReportForm /></Protected>} />
      <Route path="/app/reports" element={<Protected><MyReports /></Protected>} />
      <Route path="/app/reports/:id" element={<Protected><ReportDetail /></Protected>} />
      <Route path="/app/reports/:id/matches" element={<Protected roles={["owner", "admin"]}><MatchResults /></Protected>} />
      <Route path="/app/matches/:id" element={<Protected roles={["owner", "admin"]}><MatchDetail /></Protected>} />
      <Route path="/app/browse" element={<Protected><Browse /></Protected>} />
      <Route path="/app/claims" element={<Protected><Claims /></Protected>} />
      <Route path="/app/claims/:id" element={<Protected><ClaimDetail /></Protected>} />
      <Route path="/app/claims/:id/verify" element={<Protected roles={["owner"]}><Verify /></Protected>} />
      <Route path="/app/claims/:id/recovery" element={<Protected><Recovery /></Protected>} />
      <Route path="/app/notifications" element={<Protected><Notifications /></Protected>} />
      <Route path="/app/profile" element={<Protected><Profile /></Protected>} />
      <Route path="/app/settings" element={<Protected><Settings /></Protected>} />
      <Route path="/app/admin" element={<Protected roles={["admin"]}><Admin /></Protected>} />
      <Route path="/app/admin/items" element={<Protected roles={["admin"]}><AdminItems /></Protected>} />
      <Route path="/app/admin/claims/:id" element={<Protected roles={["admin"]}><ClaimDetail adminView /></Protected>} />
      <Route path="/app/admin/agents" element={<Protected roles={["admin"]}><AgentTimeline /></Protected>} />
      <Route path="/app/admin/evaluation" element={<Protected roles={["admin"]}><Evaluation /></Protected>} />
      <Route path="*" element={<Landing />} />
    </Routes>
  );
}
