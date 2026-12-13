/** Data layer of the WhatsApp price history (/api/price-history/): PRICE_HISTORY_IMPORT. */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, type Paginated } from "@/shared/api/http";
import type { Tone } from "@/shared/ui/Feedback";

export type ImportStatus = "PROCESSING" | "READY_FOR_REVIEW" | "COMPLETED" | "FAILED";
export type SampleStatus = "PENDING_REVIEW" | "CONFIRMED" | "DISCARDED";

export const IMPORT_STATUS_LABELS: Record<ImportStatus, string> = {
  PROCESSING: "Procesando",
  READY_FOR_REVIEW: "Lista para revisión",
  COMPLETED: "Revisada",
  FAILED: "Falló",
};

export const IMPORT_STATUS_TONES: Record<ImportStatus, Tone> = {
  PROCESSING: "neutral",
  READY_FOR_REVIEW: "warning",
  COMPLETED: "success",
  FAILED: "danger",
};

export const SAMPLE_STATUS_LABELS: Record<SampleStatus, string> = {
  PENDING_REVIEW: "Pendiente de revisión",
  CONFIRMED: "Confirmada",
  DISCARDED: "Descartada",
};

export type PriceImport = {
  id: string;
  file_name: string;
  chat_format: string;
  status: ImportStatus;
  failure_detail: string;
  uploaded_at: string;
  uploaded_by_name: string;
  fragments: number;
  pending: number;
  confirmed: number;
  discarded: number;
};

export type PriceSample = {
  id: string;
  batch_id: string;
  observed_on: string;
  extracted_product_text: string;
  quantity: number;
  unit_price: string;
  status: SampleStatus;
  product_id: string | null;
  product_code: string;
  product_name: string;
  reviewed_by_name: string;
  reviewed_at: string | null;
};

export type ReviewInput = { product_id: string | null; quantity: number; unit_price: number };

const KEY = ["price-history"] as const;

export function useImports(page: number) {
  return useQuery({
    queryKey: [...KEY, "imports", page],
    queryFn: () => api.get<Paginated<PriceImport>>("/price-history/imports/", { page, page_size: 10 }),
    placeholderData: keepPreviousData,
    // The AI extraction runs in the background: follow it while some import is processing.
    refetchInterval: (query) =>
      query.state.data?.results.some((i) => i.status === "PROCESSING") ? 3000 : false,
  });
}

export function useImport(id: string) {
  return useQuery({
    queryKey: [...KEY, "import", id],
    queryFn: () => api.get<PriceImport>(`/price-history/imports/${id}/`),
    refetchInterval: (query) => (query.state.data?.status === "PROCESSING" ? 3000 : false),
  });
}

export function useSamples(batchId: string | null, status: SampleStatus | "", page: number) {
  return useQuery({
    queryKey: [...KEY, "samples", batchId, status, page],
    queryFn: () =>
      api.get<Paginated<PriceSample>>(`/price-history/imports/${batchId}/samples/`, {
        status,
        page,
        page_size: 20,
      }),
    enabled: batchId !== null,
    placeholderData: keepPreviousData,
  });
}

export function useUploadChat() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { file: File; dateOrder: "" | "DMY" | "MDY" }) => {
      const form = new FormData();
      form.append("file", input.file);
      if (input.dateOrder) form.append("date_order", input.dateOrder);
      return api.post<PriceImport>("/price-history/imports/", form);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}

export function useReviewSample() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { id: string; action: "save" | "confirm" | "discard"; review?: ReviewInput }) =>
      input.action === "discard"
        ? api.post<PriceSample>(`/price-history/samples/${input.id}/discard/`)
        : input.action === "confirm"
          ? api.post<PriceSample>(`/price-history/samples/${input.id}/confirm/`, input.review)
          : api.patch<PriceSample>(`/price-history/samples/${input.id}/`, input.review),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}
