import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";

import { createApi } from "./api/client.ts";
import { App } from "./ui/App.tsx";
import "./index.css";

const baseUrl = import.meta.env.VITE_API_BASE_URL || window.location.origin;
const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <BrowserRouter>
        <App api={createApi(baseUrl)} baseUrl={baseUrl} />
      </BrowserRouter>
    </StrictMode>,
  );
}
