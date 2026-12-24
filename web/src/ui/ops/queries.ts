/** What the operator pages read. Two parts that read the same thing share one request. */
import { useQuery } from "@tanstack/react-query";

import type { Api } from "../../api/client.ts";
import { operatorKey, type OperatorSession } from "../../session.ts";

export interface OperatorProps {
  api: Api;
  operator: OperatorSession;
}

// The page asks for the jobs, and its tab mounts right after. That is one read, not two.
const FRESH_MS = 5_000;

function useOperatorQuery<Data>(
  operator: OperatorSession,
  name: string,
  read: (key: string) => Promise<Data>,
) {
  return useQuery({
    queryKey: operatorKey(operator.session, name),
    queryFn: () => read(operator.key),
    enabled: operator.key !== "",
    staleTime: FRESH_MS,
  });
}

export function useJobs({ api, operator }: OperatorProps) {
  return useOperatorQuery(operator, "jobs", api.adminJobs);
}

export function useRuns({ api, operator }: OperatorProps) {
  return useOperatorQuery(operator, "runs", api.adminRuns);
}

export function useDiscoveries({ api, operator }: OperatorProps) {
  return useOperatorQuery(operator, "discovery-runs", api.discoveryRuns);
}

export function useReview({ api, operator }: OperatorProps) {
  return useOperatorQuery(operator, "review", api.reviewList);
}

export function usePairs({ api, operator }: OperatorProps) {
  return useOperatorQuery(operator, "merge-suggestions", api.mergeSuggestions);
}

export function useSubmissions({ api, operator }: OperatorProps) {
  return useOperatorQuery(operator, "submissions", api.adminSubmissions);
}

export function useModels({ api, operator }: OperatorProps) {
  return useOperatorQuery(operator, "models", api.models);
}

/** How many things of each kind wait for a decision. */
export function useWaiting(props: OperatorProps) {
  const review = useReview(props).data?.total ?? 0;
  const pairs = usePairs(props).data?.length ?? 0;
  const submissions = (useSubmissions(props).data ?? []).filter(
    (item) => item.status === "pending",
  ).length;
  return { review, pairs, submissions, total: review + pairs + submissions };
}
