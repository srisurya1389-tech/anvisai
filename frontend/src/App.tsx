import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { RequireAuth } from "./components/RequireAuth";
import Landing from "./pages/Landing";
import { Login, Register } from "./pages/Auth";
import Dashboard from "./pages/Dashboard";
import ReportForm from "./pages/ReportForm";
import MyReports from "./pages/MyReports";
import ReportDetail from "./pages/ReportDetail";
import Browse from "./pages/Browse";
import MatchResults from "./pages/MatchResults";
import MatchDetail from "./pages/MatchDetail";
import Claims from "./pages/Claims";
import ClaimDetail from "./pages/ClaimDetail";
import Verify from "./pages/Verify";
import Recovery from "./pages/Recovery";
import Notifications from "./pages/Notifications";
import Profile from "./pages/Profile";
import Settings from "./pages/Settings";
import Admin from "./pages/Admin";
import AdminItems from "./pages/AdminItems";
import AgentTimeline from "./pages/AgentTimeline";
import Evaluation from "./pages/Evaluation";
import { useAuth } from "./auth";

function Protected({ children, roles }: { children: React.ReactNode; roles?: ("owner" | "finder" | "admin")[] }) {
  return <RequireAuth roles={roles}><Layout>{children}</Layout></RequireAuth>;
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
