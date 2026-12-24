import createClient, { type Middleware } from "openapi-fetch";
import type { EditableEvent, EventEdit } from "../edit.ts";
import { getOperatorKey, refuseOperatorKey } from "../session.ts";
import type { components, paths } from "./schema.d.ts";

export type EventSummary = components["schemas"]["EventSummaryOut"];
export type EventDetail = components["schemas"]["EventDetailOut"];
export type EnrollmentRow = components["schemas"]["EnrollmentRowOut"];
export type FacetsOut = components["schemas"]["FacetsOut"];
type HealthOut = components["schemas"]["HealthOut"];
export type JobStateOut = components["schemas"]["JobStateOut"];
export type ScrapeRunOut = components["schemas"]["ScrapeRunOut"];
export type DiscoveryRunOut = components["schemas"]["DiscoveryRunOut"];
export type SubmissionIn = components["schemas"]["SubmissionIn"];
export type SubmissionPrefill = components["schemas"]["SubmissionPrefillOut"];
type SubmissionOut = components["schemas"]["SubmissionOut"];
type MergeSuggestion = components["schemas"]["MergeSuggestionOut"];
type ReviewPage = components["schemas"]["ReviewPageOut"];
export type Analysis = components["schemas"]["AnalysisOut"];
type ModelProfiles = components["schemas"]["ModelProfilesOut"];
export type ModelProfile = components["schemas"]["ModelProfileOut"];
export type ModelProvider = components["schemas"]["ProviderOut"];
type ModelEdit = components["schemas"]["ModelProfileEdit"];
type ModelTest = components["schemas"]["ModelTestOut"];
export type MergeSide = components["schemas"]["MergeSideOut"];
type EventQuery = NonNullable<paths["/api/v1/events"]["get"]["parameters"]["query"]>;

// A page has 200 phases, so this is far more than the catalog holds.
const DEADLINE_PAGES = 20;

export interface EventPage {
  items: EventSummary[];
  nextCursor: string | null;
  total: number;
}

/** The API answered that there is nothing at this address. */
export class NotFoundError extends Error {}

/** A crawl is running, so the catalog cannot change now. */
export class CatalogBusyError extends Error {}

/** The API refused a call, and its code and HTTP status say why. */
export class ApiProblem extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, status = 0) {
    super(code);
    this.code = code;
    this.status = status;
  }
}

/** The API did not accept the operator key: 401 for a wrong key, 403 for a key without the right. */
export function isRefused(error: unknown): boolean {
  return error instanceof ApiProblem && (error.status === 401 || error.status === 403);
}

function problem(error: unknown, response: Response): ApiProblem {
  const code = typeof error === "object" && error !== null && "code" in error ? error.code : "";
  return new ApiProblem(typeof code === "string" ? code : "", response.status);
}

const KEY_HEADER = "X-API-Key";

function authHeader(apiKey: string): Record<string, string> {
  return { [KEY_HEADER]: apiKey };
}

/**
 * One place for a refused key: an operator call that answers 401 forgets the key.
 *
 * A late 401 for a key that was already replaced is ignored, so it cannot wipe the new key.
 */
const forgetRefusedKey: Middleware = {
  onResponse({ request, response }) {
    if (response.status === 401 && request.headers.get(KEY_HEADER) === getOperatorKey()) {
      refuseOperatorKey();
    }
    return undefined;
  },
};

export function createApi(baseUrl: string, fetchImpl: typeof fetch = fetch) {
  const client = createClient<paths>({ baseUrl, fetch: fetchImpl });
  client.use(forgetRefusedKey);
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
      const { data, error, response } = await client.GET("/api/v1/events/{event_id}", {
        params: { path: { event_id: id } },
      });
      if (response.status === 404) {
        throw new NotFoundError("event");
      }
      if (error || !data) {
        throw new Error("event");
      }
      return data;
    },
    async municipalities(q: string): Promise<components["schemas"]["MunicipalityOut"][]> {
      const { data, error } = await client.GET("/api/v1/geo/municipalities", {
        params: { query: { q } },
      });
      if (error || !data) {
        throw new Error("municipalities");
      }
      return data;
    },
    async enrollments(query: EventQuery = {}): Promise<EnrollmentRow[]> {
      const rows: EnrollmentRow[] = [];
      let cursor: string | undefined;
      for (let page = 0; page < DEADLINE_PAGES; page += 1) {
        const { data, error } = await client.GET("/api/v1/calendar/enrollments", {
          params: { query: { ...query, limit: 200, cursor } },
        });
        if (error || !data) {
          throw new Error("enrollments");
        }
        rows.push(...data.items);
        if (!data.next_cursor) {
          break;
        }
        cursor = data.next_cursor;
      }
      return rows;
    },
    async elevation(id: string): Promise<[number, number][]> {
      const { data, error } = await client.GET("/api/v1/distances/{distance_id}/elevation", {
        params: { path: { distance_id: id } },
      });
      if (error || !data) {
        throw new Error("elevation");
      }
      // The document says pairs. The client library widens a pair to a list.
      return data.samples as [number, number][];
    },
    async facets(query: EventQuery): Promise<FacetsOut> {
      const { data, error } = await client.GET("/api/v1/events/facets", { params: { query } });
      if (error || !data) {
        throw new Error("facets");
      }
      return data;
    },
    async health(): Promise<HealthOut> {
      const { data, error } = await client.GET("/api/v1/health");
      if (error || !data) {
        throw new Error("health");
      }
      return data;
    },
    async adminJobs(apiKey: string): Promise<JobStateOut[]> {
      const { data, error, response } = await client.GET("/api/v1/admin/jobs", {
        headers: authHeader(apiKey),
      });
      if (error || !data) {
        throw problem(error, response);
      }
      return data.items;
    },
    async adminRuns(apiKey: string): Promise<ScrapeRunOut[]> {
      const { data, error, response } = await client.GET("/api/v1/admin/runs", {
        headers: authHeader(apiKey),
      });
      if (error || !data) {
        throw problem(error, response);
      }
      return data.items;
    },
    async discoveryRuns(apiKey: string): Promise<DiscoveryRunOut[]> {
      const { data, error, response } = await client.GET("/api/v1/admin/discovery-runs", {
        headers: authHeader(apiKey),
      });
      if (error || !data) {
        throw problem(error, response);
      }
      return data.items;
    },
    async triggerSync(apiKey: string, sourceId = ""): Promise<string> {
      const { data, error, response } = await client.POST("/api/v1/admin/sync", {
        headers: authHeader(apiKey),
        body: { kind: sourceId ? "source" : "full", source_id: sourceId },
      });
      if (error || !data) {
        throw problem(error, response);
      }
      return data.job_id;
    },
    async adminSubmissions(apiKey: string): Promise<SubmissionOut[]> {
      const { data, error, response } = await client.GET("/api/v1/admin/submissions", {
        headers: authHeader(apiKey),
      });
      if (error || !data) {
        throw problem(error, response);
      }
      return data.items;
    },
    async approveSubmission(apiKey: string, id: string): Promise<SubmissionOut> {
      const { data, error, response } = await client.POST(
        "/api/v1/admin/submissions/{submission_id}/approve",
        {
          headers: authHeader(apiKey),
          params: { path: { submission_id: id } },
          body: { review_note: "" },
        },
      );
      if (error || !data) {
        throw problem(error, response);
      }
      return data;
    },
    async rejectSubmission(apiKey: string, id: string): Promise<SubmissionOut> {
      const { data, error, response } = await client.POST(
        "/api/v1/admin/submissions/{submission_id}/reject",
        {
          headers: authHeader(apiKey),
          params: { path: { submission_id: id } },
          body: { review_note: "" },
        },
      );
      if (error || !data) {
        throw problem(error, response);
      }
      return data;
    },
    async mergeSuggestions(apiKey: string): Promise<MergeSuggestion[]> {
      const { data, error, response } = await client.GET("/api/v1/admin/merge-suggestions", {
        headers: authHeader(apiKey),
      });
      if (error || !data) {
        throw problem(error, response);
      }
      return data.items;
    },
    async reviewList(apiKey: string): Promise<ReviewPage> {
      const { data, error, response } = await client.GET("/api/v1/admin/review", {
        headers: authHeader(apiKey),
        params: { query: { limit: 200 } },
      });
      if (error || !data) {
        throw problem(error, response);
      }
      return data;
    },
    async mergeEvents(apiKey: string, keepId: string, duplicateId: string): Promise<void> {
      const { error } = await client.POST("/api/v1/admin/events/merge", {
        headers: authHeader(apiKey),
        body: { keep_id: keepId, duplicate_id: duplicateId },
      });
      if (error) {
        throw "code" in error && error.code === "catalog_busy"
          ? new CatalogBusyError("merge")
          : new Error("merge");
      }
    },
    async dismissSuggestion(apiKey: string, firstId: string, secondId: string): Promise<void> {
      const { response } = await client.POST("/api/v1/admin/merge-suggestions/dismiss", {
        headers: authHeader(apiKey),
        body: { first_id: firstId, second_id: secondId },
      });
      if (!response.ok) {
        throw new Error("dismiss");
      }
    },
    async capabilities(apiKey: string): Promise<{ analysis: boolean }> {
      const { data, error, response } = await client.GET("/api/v1/admin/capabilities", {
        headers: authHeader(apiKey),
      });
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    async models(apiKey: string): Promise<ModelProfiles> {
      const { data, error, response } = await client.GET("/api/v1/admin/models", {
        headers: authHeader(apiKey),
      });
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    async chooseModel(
      apiKey: string,
      use: ModelProfile["use"],
      body: ModelEdit,
    ): Promise<ModelProfiles> {
      const { data, error, response } = await client.PUT("/api/v1/admin/models/{use}", {
        headers: authHeader(apiKey),
        params: { path: { use } },
        body,
      });
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    /** Delete the choice and its key, so the environment decides again. */
    async resetModel(apiKey: string, use: ModelProfile["use"]): Promise<ModelProfiles> {
      const { data, error, response } = await client.DELETE("/api/v1/admin/models/{use}", {
        headers: authHeader(apiKey),
        params: { path: { use } },
      });
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    async testModel(apiKey: string, use: ModelProfile["use"]): Promise<ModelTest> {
      const { data, error, response } = await client.POST("/api/v1/admin/models/{use}/test", {
        headers: authHeader(apiKey),
        params: { path: { use } },
      });
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    async editableEvent(apiKey: string, id: string): Promise<EditableEvent> {
      const { data, error, response } = await client.GET("/api/v1/admin/events/{event_id}", {
        headers: authHeader(apiKey),
        params: { path: { event_id: id } },
      });
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    async editEvent(apiKey: string, id: string, body: EventEdit): Promise<EditableEvent> {
      const { data, error, response } = await client.PATCH("/api/v1/admin/events/{event_id}", {
        headers: authHeader(apiKey),
        params: { path: { event_id: id } },
        body,
      });
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    /** Without a file, the server reads the stored link. */
    async analyseEvent(apiKey: string, id: string, file: File | null): Promise<Analysis> {
      const upload = file ? { body: file.name, bodySerializer: () => file } : {};
      const { data, error, response } = await client.POST(
        "/api/v1/admin/events/{event_id}/analysis",
        {
          headers: {
            ...authHeader(apiKey),
            ...(file ? { "Content-Type": "application/pdf" } : {}),
          },
          params: { path: { event_id: id } },
          ...upload,
        },
      );
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    async prefillSubmission(url: string): Promise<SubmissionPrefill> {
      const { data, error, response } = await client.POST("/api/v1/submissions/prefill", {
        body: { url },
      });
      if (!data) {
        throw problem(error, response);
      }
      return data;
    },
    async createSubmission(body: SubmissionIn): Promise<SubmissionOut> {
      const { data, error } = await client.POST("/api/v1/submissions", { body });
      if (error || !data) {
        throw new Error("createSubmission");
      }
      return data;
    },
  };
}

export type Api = ReturnType<typeof createApi>;
