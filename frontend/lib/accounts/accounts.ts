import { ApiError, apiFetch } from "@/lib/api";

export interface Account {
  id: string;
  name: string;
  icon_key: string;
  balance: number;
  is_primary: boolean;
  is_archived: boolean;
}

export type AccountResult = { account: Account } | { error: string };

function toAccountError(err: unknown, fallback: string): { error: string } {
  return {
    error: err instanceof ApiError ? err.message || fallback : fallback,
  };
}

export async function getAccounts(options?: {
  includeArchived?: boolean;
}): Promise<Account[] | null> {
  try {
    const query = options?.includeArchived ? "?include_archived=true" : "";
    return await apiFetch<Account[]>(`/api/v1/accounts${query}`, {
      cache: "no-store",
    });
  } catch {
    return null;
  }
}

export async function createAccount(data: {
  name: string;
  icon_key?: string;
}): Promise<AccountResult> {
  try {
    const account = await apiFetch<Account>("/api/v1/accounts", {
      method: "POST",
      body: JSON.stringify(data),
    });
    return { account };
  } catch (err) {
    return toAccountError(err, "Failed to create account.");
  }
}

export async function updateAccount(
  id: string,
  data: {
    name?: string;
    icon_key?: string;
  },
): Promise<AccountResult> {
  try {
    const account = await apiFetch<Account>(`/api/v1/accounts/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
    return { account };
  } catch (err) {
    return toAccountError(err, "Failed to update account.");
  }
}

async function accountAction(
  id: string,
  action: "primary" | "archive" | "unarchive",
  fallbackMessage: string,
): Promise<AccountResult> {
  try {
    const account = await apiFetch<Account>(
      `/api/v1/accounts/${id}/${action}`,
      { method: "POST" },
    );
    return { account };
  } catch (err) {
    return toAccountError(err, fallbackMessage);
  }
}

export const setPrimaryAccount = (id: string) =>
  accountAction(id, "primary", "Failed to set primary account.");
export const archiveAccount = (id: string) =>
  accountAction(id, "archive", "Failed to archive account.");
export const unarchiveAccount = (id: string) =>
  accountAction(id, "unarchive", "Failed to unarchive account.");
