import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useMemo } from "react";
import { Route, Routes, useLocation } from "react-router";
import type { Api } from "../api/client.ts";
import { Agenda } from "./agenda/Agenda.tsx";
import { CrashPanel } from "./CrashPanel.tsx";
import { Detail } from "./detail/Detail.tsx";
import { EditPage } from "./edit/EditPage.tsx";
import { Explorer } from "./explorer/Explorer.tsx";
import { Content, SkipLink } from "./layout/Content.tsx";
import { Header } from "./layout/Header.tsx";
import { OpsPage } from "./ops/OpsPage.tsx";
import { NotFound } from "./NotFound.tsx";
import { DeadlinesPage } from "./prazos/DeadlinesPage.tsx";
import { SubmitPage } from "./submit/SubmitPage.tsx";

export function App({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const client = useMemo(
    () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
    [],
  );
  // A new page starts without the failure of the last one.
  const { pathname } = useLocation();
  return (
    <QueryClientProvider client={client}>
      <SkipLink />
      <Header />
      <Content>
        <CrashPanel key={pathname}>
        <Routes>
          <Route path="/" element={<Explorer api={api} baseUrl={baseUrl} />} />
          <Route path="/events/:id" element={<Detail api={api} baseUrl={baseUrl} />} />
          <Route path="/events/:id/editar" element={<EditPage api={api} />} />
          <Route path="/agenda" element={<Agenda api={api} baseUrl={baseUrl} />} />
          <Route path="/calendar" element={<DeadlinesPage api={api} baseUrl={baseUrl} />} />
          <Route path="/prazos" element={<DeadlinesPage api={api} baseUrl={baseUrl} />} />
          <Route path="/ops" element={<OpsPage api={api} />} />
          <Route path="/submit" element={<SubmitPage api={api} />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
        </CrashPanel>
      </Content>
    </QueryClientProvider>
  );
}
