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
  historical_stats: Array<{
    finisher_count: number;
    winning_time_seconds?: number | null;
    median_time_seconds?: number | null;
  }>;
}

export interface EnrollmentRow {
  name: string;
  phase_name: string;
  opens_at?: string;
  closes_at: string;
}

export interface ResultRow {
  athlete_name: string;
  finish_time_seconds: number | null;
}

export interface TrackedSummary {
  races_completed: number;
  total_km: number;
  total_elevation_gain_m: number;
  podiums: number;
  average_pace_sec_per_km: number | null;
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
    async enrollments(): Promise<EnrollmentRow[]> {
      const { data, error } = await client.GET("/api/v1/calendar/enrollments");
      if (error || !data) {
        throw new Error("enrollments");
      }
      return data.items as EnrollmentRow[];
    },
    async results(id: string): Promise<ResultRow[]> {
      const { data, error } = await client.GET("/api/v1/events/{event_id}/results", {
        params: { path: { event_id: id } },
      });
      if (error || !data) {
        throw new Error("results");
      }
      return data.items as ResultRow[];
    },
    async trackedSummary(apiKey: string, id: string): Promise<TrackedSummary> {
      const { data, error } = await client.GET("/api/v1/tracked/{entity_id}/results", {
        params: { path: { entity_id: id }, header: { "X-API-Key": apiKey } },
      });
      if (error || !data) {
        throw new Error("summary");
      }
      return data as unknown as TrackedSummary;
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
