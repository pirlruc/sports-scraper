import createClient from "openapi-fetch";

import type { components, paths } from "./schema.d.ts";

export type EventSummary = components["schemas"]["EventSummaryOut"];
export type EventDetail = components["schemas"]["EventDetailOut"];
export type EnrollmentRow = components["schemas"]["EnrollmentRowOut"];
export type ResultRow = components["schemas"]["ResultOut"];
export type TrackedSummary = components["schemas"]["TrackedSummaryOut"];
type TrackedEntity = components["schemas"]["TrackedOut"];
type EventQuery = NonNullable<paths["/api/v1/events"]["get"]["parameters"]["query"]>;

export interface EventPage {
  items: EventSummary[];
  nextCursor: string | null;
  total: number;
}

export function createApi(baseUrl: string, fetchImpl: typeof fetch = fetch) {
  const client = createClient<paths>({ baseUrl, fetch: fetchImpl });
  return {
    async events(query: EventQuery): Promise<EventPage> {
      const { data, error } = await client.GET("/api/v1/events", { params: { query } });
      if (error || !data) {
        throw new Error("events");
      }
      return {
        items: data.items,
        nextCursor: data.next_cursor ? data.next_cursor : null,
        total: data.total ?? data.items.length,
      };
    },
    async event(id: string): Promise<EventDetail> {
      const { data, error } = await client.GET("/api/v1/events/{event_id}", {
        params: { path: { event_id: id } },
      });
      if (error || !data) {
        throw new Error("event");
      }
      return data;
    },
    async municipalities(q: string): Promise<components["schemas"]["MunicipalityOut"][]> {
      const { data, error } = await client.GET("/api/v1/geo/municipalities", { params: { query: { q } } });
      if (error || !data) {
        throw new Error("municipalities");
      }
      return data;
    },
    async enrollments(): Promise<EnrollmentRow[]> {
      const { data, error } = await client.GET("/api/v1/calendar/enrollments");
      if (error || !data) {
        throw new Error("enrollments");
      }
      return data.items;
    },
    async elevation(id: string): Promise<[number, number][]> {
      const { data, error } = await client.GET("/api/v1/distances/{distance_id}/elevation", {
        params: { path: { distance_id: id } },
      });
      if (error || !data) {
        throw new Error("elevation");
      }
      return data.samples;
    },
    async results(id: string): Promise<ResultRow[]> {
      const { data, error } = await client.GET("/api/v1/events/{event_id}/results", {
        params: { path: { event_id: id } },
      });
      if (error || !data) {
        throw new Error("results");
      }
      return data.items;
    },
    async trackedSummary(apiKey: string, id: string): Promise<TrackedSummary> {
      const { data, error } = await client.GET("/api/v1/tracked/{entity_id}/results", {
        params: { path: { entity_id: id }, header: { "X-API-Key": apiKey } },
      });
      if (error || !data) {
        throw new Error("summary");
      }
      return data;
    },
    async createTracked(apiKey: string, displayName: string): Promise<TrackedEntity> {
      const { data, error } = await client.POST("/api/v1/tracked", {
        params: { header: { "X-API-Key": apiKey } },
        body: { entity_type: "athlete", display_name: displayName, aliases: [], notes: "" },
      });
      if (error || !data) {
        throw new Error("tracked");
      }
      return data;
    },
  };
}

export type Api = ReturnType<typeof createApi>;
