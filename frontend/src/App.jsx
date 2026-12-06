import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Assets from "./pages/Assets";
import AssetDetail from "./pages/AssetDetail";
import Maintenance from "./pages/Maintenance";
import Predictions from "./pages/Predictions";
import Assistant from "./pages/Assistant";
import Analytics from "./pages/Analytics";
import Reports from "./pages/Reports";
import DataUpload from "./pages/DataUpload";
import Users from "./pages/Users";

function Protected({ roles, children }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
      <Route element={<Protected><Layout /></Protected>}>
        <Route index element={<Dashboard />} />
        <Route path="assets" element={<Assets />} />
        <Route path="assets/:id" element={<AssetDetail />} />
        <Route path="maintenance" element={<Maintenance />} />
        <Route path="predictions" element={<Predictions />} />
        <Route path="assistant" element={<Assistant />} />
        <Route path="analytics" element={<Protected roles={["admin", "manager"]}><Analytics /></Protected>} />
        <Route path="reports" element={<Protected roles={["admin", "manager"]}><Reports /></Protected>} />
        <Route path="data" element={<Protected roles={["admin", "manager"]}><DataUpload /></Protected>} />
        <Route path="users" element={<Protected roles={["admin"]}><Users /></Protected>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
