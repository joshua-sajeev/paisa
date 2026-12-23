import { apiFetch } from "@/lib/api";
import { TransactionCategory, TransactionType } from "@/components/transactions/transaction-utils";

export interface Template {
  id: string;
  name: string;
  type: TransactionType;
  category: TransactionCategory;
  from_account_id: string | null;
  to_account_id: string | null;
  jar_id: string | null;
  amount: number | null;
  is_archived: boolean;
}

export interface TemplateCreate {
  name: string;
  type: TransactionType;
  category: TransactionCategory;
  from_account_id?: string | null;
  to_account_id?: string | null;
  jar_id?: string | null;
  amount?: number | null;
}

export async function getTemplates(includeArchived = false): Promise<Template[]> {
  const query = includeArchived ? "?include_archived=true" : "";
  return apiFetch<Template[]>(`/api/v1/templates${query}`);
}

export async function createTemplate(payload: TemplateCreate): Promise<Template> {
  return apiFetch<Template>("/api/v1/templates", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateTemplate(
  id: string,
  payload: Partial<TemplateCreate>
): Promise<Template> {
  return apiFetch<Template>(`/api/v1/templates/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function archiveTemplate(id: string): Promise<Template> {
  return apiFetch<Template>(`/api/v1/templates/${id}/archive`, {
    method: "POST",
  });
}

export async function unarchiveTemplate(id: string): Promise<Template> {
  return apiFetch<Template>(`/api/v1/templates/${id}/unarchive`, {
    method: "POST",
  });
}

export async function deleteTemplate(id: string): Promise<void> {
  await apiFetch<void>(`/api/v1/templates/${id}`, {
    method: "DELETE",
  });
}
