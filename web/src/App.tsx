import { NavLink, Route, Routes } from "react-router-dom";
import { BacktestPage } from "./pages/BacktestPage";
import { SyncPage } from "./pages/SyncPage";

export default function App() {
  return (
    <div className="app-shell">
      <div className="container">
        <header className="ql-header">
          <div className="ql-header-content">
            <h1>Quant Lab</h1>
            <p>A 股量化回测 · 行情同步（adata）</p>
          </div>
          <div className="ql-header-actions">
            <nav className="tabs">
              <NavLink to="/" className={({ isActive }) => `tab${isActive ? " active" : ""}`} end>
                策略回测
              </NavLink>
              <NavLink
                to="/sync"
                className={({ isActive }) => `tab${isActive ? " active" : ""}`}
              >
                行情同步
              </NavLink>
            </nav>
          </div>
        </header>

        <Routes>
          <Route path="/" element={<BacktestPage />} />
          <Route path="/sync" element={<SyncPage />} />
        </Routes>
      </div>
    </div>
  );
}
