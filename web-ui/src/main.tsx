import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import App from "./App";
import { AskPage, FriendsPage, MatchPage, NaturePage, TodayPage, YearAheadPage } from "./pages";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        {/* App is the layout route: it owns the shared state + shell, and the
            pages below render inside its <Outlet>. */}
        <Route element={<App />}>
          <Route index element={<NaturePage />} />
          <Route path="ask" element={<AskPage />} />
          <Route path="today" element={<TodayPage />} />
          <Route path="year" element={<YearAheadPage />} />
          <Route path="friends" element={<FriendsPage />} />
          <Route path="match" element={<MatchPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
