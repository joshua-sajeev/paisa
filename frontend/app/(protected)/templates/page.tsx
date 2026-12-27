"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  createTemplate,
  deleteTemplate,
  getTemplates,
  Template,
  updateTemplate,
} from "@/lib/templates";
import {
  formatMoney,
  getTypeClasses,
  TransactionCategory,
  TransactionIcon,
  TransactionType,
} from "@/components/transactions/transaction-utils";
import { apiFetch } from "@/lib/api";

interface JarOption {
  id: string;
  name: string;
}

interface AccountOption {
  id: string;
  name: string;
}

function TemplateGridCard({
  template,
  accLabel,
  jarName,
  showActions,
  onToggleActions,
  onEdit,
  onDelete,
}: {
  template: Template;
  accLabel: string;
  jarName?: string;
  showActions: boolean;
  onToggleActions: (id: string | null) => void;
  onEdit: (t: Template) => void;
  onDelete: (t: Template) => void;
}) {
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const longPressedRef = useRef(false);

  const styles = getTypeClasses(template.type);
  const amountPrefix =
    template.type === "income" ? "+" : template.type === "expense" ? "-" : "";

  function clearTimer() {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }

  function handlePointerDown() {
    longPressedRef.current = false;
    clearTimer();
    timerRef.current = setTimeout(() => {
      longPressedRef.current = true;
      onToggleActions(template.id);
    }, 450);
  }

  function handleClickCapture(event: React.MouseEvent<HTMLAnchorElement>) {
    if (longPressedRef.current || showActions) {
      event.preventDefault();
      longPressedRef.current = false;
    }
  }

  return (
    <div
      className="relative aspect-square select-none overflow-hidden rounded-2xl border border-amber-900/5 bg-white p-3.5 shadow-sm"
      onPointerDown={handlePointerDown}
      onPointerUp={clearTimer}
      onPointerCancel={clearTimer}
      onPointerLeave={clearTimer}
      onContextMenu={(e) => {
        e.preventDefault();
        onToggleActions(showActions ? null : template.id);
      }}
    >
      <Link
        href={`/transactions/add?templateId=${encodeURIComponent(template.id)}`}
        onClickCapture={handleClickCapture}
        className="flex h-full flex-col justify-between"
      >
        <div className="flex items-start justify-between gap-2">
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${styles.icon}`}
          >
            <TransactionIcon type={template.type} category={template.category} />
          </div>
          {template.amount ? (
            <span className={`text-sm font-bold tracking-tight ${styles.amount}`}>
              {amountPrefix}
              {formatMoney(template.amount)}
            </span>
          ) : null}
        </div>

        <div className="min-w-0">
          <h3 className="truncate text-sm font-bold text-[#0b1c30]">
            {template.name}
          </h3>
          <p className="mt-0.5 truncate text-[11px] text-[#737686]">
            {template.category.charAt(0).toUpperCase() + template.category.slice(1)}
            {accLabel ? ` · ${accLabel}` : ""}
          </p>
          {jarName ? (
            <p className="truncate text-[11px] text-[#737686]">{jarName}</p>
          ) : null}
        </div>
      </Link>

      {showActions && (
        <div
          className="absolute inset-0 flex items-center justify-center gap-3 bg-white/95 backdrop-blur-sm"
          onClick={() => onToggleActions(null)}
        >
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onToggleActions(null);
              onEdit(template);
            }}
            aria-label="Edit template"
            className="flex h-11 w-11 items-center justify-center rounded-full bg-blue-50 text-[#067FF3]"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4 12.5-12.5z"/></svg>
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onToggleActions(null);
              onDelete(template);
            }}
            aria-label="Delete template"
            className="flex h-11 w-11 items-center justify-center rounded-full bg-rose-50 text-[#EF4444]"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>
          </button>
        </div>
      )}
    </div>
  );
}

export default function TemplatesPage() {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [activeActionsId, setActiveActionsId] = useState<string | null>(null);
  const [newName, setNewName] = useState("");
  const [newType, setNewType] = useState<TransactionType>("expense");
  const [newCategory, setNewCategory] = useState<TransactionCategory>("food");
  const [newJarId, setNewJarId] = useState("");
  const [newFromAccountId, setNewFromAccountId] = useState("");
  const [newToAccountId, setNewToAccountId] = useState("");
  const [newAmount, setNewAmount] = useState("");
  const [jars, setJars] = useState<JarOption[]>([]);
  const [accounts, setAccounts] = useState<AccountOption[]>([]);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await getTemplates(false);
      setTemplates(data);
    } catch {
      setError("Failed to load templates.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    apiFetch<JarOption[]>("/api/v1/jars")
      .then(setJars)
      .catch(() => setJars([]));
    apiFetch<AccountOption[]>("/api/v1/accounts")
      .then(setAccounts)
      .catch(() => setAccounts([]));
  }, []);

  async function handleDelete(t: Template) {
    try {
      await deleteTemplate(t.id);
      await load();
    } catch {
      setError("Failed to delete template.");
    }
  }

  function startEdit(t: Template) {
    setEditingId(t.id);
    setNewName(t.name);
    setNewType(t.type);
    setNewCategory(t.category);
    setNewFromAccountId(t.from_account_id ?? "");
    setNewToAccountId(t.to_account_id ?? "");
    setNewJarId(t.jar_id ?? "");
    setNewAmount(t.amount ? String(t.amount / 100) : "");
    setShowCreate(true);
    setError("");
  }

  function resetForm() {
    setEditingId(null);
    setNewName("");
    setNewFromAccountId("");
    setNewToAccountId("");
    setNewJarId("");
    setNewAmount("");
    setShowCreate(false);
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!newName.trim()) return;
    if ((newType === "expense" || newType === "transfer") && !newFromAccountId) {
      setError("Source account is required.");
      return;
    }
    if ((newType === "income" || newType === "transfer") && !newToAccountId) {
      setError("Destination account is required.");
      return;
    }
    setError("");
    try {
      const amtPaise = newAmount.trim()
        ? Math.round(Number(newAmount) * 100)
        : null;
      const payload = {
        name: newName.trim(),
        type: newType,
        category: newCategory,
        from_account_id: newFromAccountId || null,
        to_account_id: newToAccountId || null,
        jar_id: newJarId || null,
        amount: amtPaise && amtPaise > 0 ? amtPaise : null,
      };
      if (editingId) {
        await updateTemplate(editingId, payload);
      } else {
        await createTemplate(payload);
      }
      resetForm();
      await load();
    } catch {
      setError(editingId ? "Failed to update template." : "Failed to create template.");
    }
  }

  return (
    <main className="min-h-full pb-28">
      <header className="sticky top-0 z-30 flex items-center justify-between px-4 py-4 backdrop-blur-xl">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0b1c30]">
            Templates
          </h1>
          <p className="mt-1 text-sm text-[#737686]">
            Quick-fill presets for transactions
          </p>
        </div>
        <button
          type="button"
          onClick={() => (showCreate ? resetForm() : setShowCreate(true))}
          className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white"
        >
          {showCreate ? "Cancel" : "+ New"}
        </button>
      </header>

      <div className="space-y-4 px-4">

        {showCreate && (
          <form
            onSubmit={handleCreate}
            className="space-y-3 rounded-xl bg-white p-4 shadow-sm"
          >
            <input
              type="text"
              placeholder="Template name (e.g. Morning Coffee)"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              required
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={newType}
                onChange={(e) => setNewType(e.target.value as TransactionType)}
                className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs"
              >
                <option value="expense">Expense</option>
                <option value="income">Income</option>
                <option value="transfer">Transfer</option>
              </select>
              <select
                value={newCategory}
                onChange={(e) =>
                  setNewCategory(e.target.value as TransactionCategory)
                }
                className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs"
              >
                <option value="food">Food</option>
                <option value="transport">Transport</option>
                <option value="groceries">Groceries</option>
                <option value="entertainment">Entertainment</option>
                <option value="health">Health</option>
                <option value="housing">Housing</option>
                <option value="donation">Donation</option>
                <option value="investment">Investment</option>
                <option value="transfer">Transfer</option>
                <option value="other">Other</option>
              </select>
            </div>
            {(newType === "expense" || newType === "transfer") && (
              <select
                value={newFromAccountId}
                onChange={(e) => setNewFromAccountId(e.target.value)}
                required
                className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs"
              >
                <option value="">Select source account</option>
                {accounts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            )}
            {(newType === "income" || newType === "transfer") && (
              <select
                value={newToAccountId}
                onChange={(e) => setNewToAccountId(e.target.value)}
                required
                className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs"
              >
                <option value="">Select destination account</option>
                {accounts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            )}
            <select
              value={newJarId}
              onChange={(e) => setNewJarId(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs"
            >
              <option value="">No jar (optional)</option>
              {jars.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.name}
                </option>
              ))}
            </select>
            <input
              type="number"
              min="1"
              step="any"
              placeholder="Amount in ₹ (optional)"
              value={newAmount}
              onChange={(e) => setNewAmount(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-blue-600 py-2 text-xs font-semibold text-white"
            >
              {editingId ? "Update Template" : "Save Template"}
            </button>
          </form>
        )}

        {error && (
          <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </p>
        )}

        {loading ? (
          <div className="space-y-2">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-16 animate-pulse rounded-xl bg-white" />
            ))}
          </div>
        ) : templates.length === 0 ? (
          <div className="rounded-xl bg-white p-6 text-center shadow-sm">
            <p className="text-sm text-slate-500">No templates yet.</p>
            <button
              type="button"
              onClick={() => setShowCreate(true)}
              className="mt-3 inline-block rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white"
            >
              + Create Template
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            {templates.map((t) => {
              const fromAcc = accounts.find((a) => a.id === t.from_account_id)?.name;
              const toAcc = accounts.find((a) => a.id === t.to_account_id)?.name;
              const jarName = jars.find((j) => j.id === t.jar_id)?.name;
              const accLabel =
                t.type === "transfer" && fromAcc && toAcc
                  ? `${fromAcc} → ${toAcc}`
                  : fromAcc || toAcc || "";

              return (
                <TemplateGridCard
                  key={t.id}
                  template={t}
                  accLabel={accLabel}
                  jarName={jarName}
                  showActions={activeActionsId === t.id}
                  onToggleActions={setActiveActionsId}
                  onEdit={startEdit}
                  onDelete={handleDelete}
                />
              );
            })}
          </div>
        )}
      </div>
    </main>
  );
}
