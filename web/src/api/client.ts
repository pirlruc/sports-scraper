import createClient from "openapi-fetch";

import type { paths } from "./schema.d.ts";

export interface EventSummary {
  id: string;
  slug: string;
  name: string;
  event_type: string;
  region: string;
  district: string;
  municipality: string;
  latitude: number | null;
  longitude: number | null;
  start_date: string;
  enrollment_status: string;
  certifications: string[];
}

export interface EventDetail extends EventSummary {
  distances: Array<{
    id: string;
    name: string;
    distance_km: number;
    elevation_gain_m: number | null;
    elevation_loss_m: number | null;
    cutoff_minutes: number | null;
    aid_stations_count: number | null;
    itra_points: number | null;
    utmb_index_category: string;
    gpx_url: string;
  }>;
  enrollment_windows: Array<{ phase_name: string; price_eur: string; opens_at: string; closes_at: string }>;
  logistics: { mandatory_gear_summary: string; regulamento_url?: string };
  regulamento_url: string;
  historical_stats: Array<{ finisher_count: number }>;
}

export function createApi(baseUrl: string, fetchImpl: typeof fetch = fetch) {
  const client = createClient<paths>({ baseUrl, fetch: fetchImpl });
  return {
    async events(query: Record<string, string>): Promise<EventSummary[]> {
      const { data, error } = await client.GET("/api/v1/events", { params: { query } });
      if (error || !data) {
        throw new Error("events");
      }
      return data.items as EventSummary[];
    },
    async event(id: string): Promise<EventDetail> {
      const { data, error } = await client.GET("/api/v1/events/{event_id}", {
        params: { path: { event_id: id } },
      });
      if (error || !data) {
        throw new Error("event");
      }
      return data as unknown as EventDetail;
    },
    async enrollments(): Promise<Array<{ name: string; phase_name: string; closes_at: string }>> {
      const { data, error } = await client.GET("/api/v1/calendar/enrollments");
      if (error || !data) {
        throw new Error("enrollments");
      }
      return data.items as Array<{ name: string; phase_name: string; closes_at: string }>;
    },
    async createTracked(apiKey: string, displayName: string): Promise<{ id: string }> {
      const { data, error } = await client.POST("/api/v1/tracked", {
        params: { header: { "X-API-Key": apiKey } },
        body: { entity_type: "athlete", display_name: displayName, aliases: [], notes: "" },
      });
      if (error || !data) {
        throw new Error("tracked");
      }
      return data as { id: string };
    },
  };
}

export type Api = ReturnType<typeof createApi>;
