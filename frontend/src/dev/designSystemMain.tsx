import "@/shared/zodConfig";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "../index.css";

import { DesignSystemPage } from "./DesignSystemPage";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={new QueryClient()}>
      <DesignSystemPage />
    </QueryClientProvider>
  </StrictMode>,
);
