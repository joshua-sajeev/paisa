"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { ApiError, apiFetch } from "@/lib/api";

import StatementHeader from "./StatementHeader";
import StatementFilters, {
  type DateRange,
} from "./StatementFilters";
import StatementTransactionList from "./StatementTransactionList";
import StatementPagination from "./StatementPagination";

export type StatementTransaction = {
  id: string;
  name: string;
  occurred_at: string;
  type: "income" | "expense" | "transfer";
  category: string;
  jar_name: string | null;
  account?: string | null;
  amount: number;
  balance_after: number;
  day_closing_balance: number;
};

type StatementJar = {
  id: string;
  name: string;
  is_archived?: boolean;
};

export type StatementAccount = {
  id: string;
  name: string;
  icon_key: string;
  balance: number;
  is_primary: boolean;
  is_archived: boolean;
};

type StatementResponse = {
  account: StatementAccount;
  transactions: StatementTransaction[];
  total: number;
  summary: { inflow: number; outflow: number; net: number };
  next_cursor: string | null;
};

const PAGE_SIZE = 20;

export default function AccountStatement({
  accountId,
}: {
  accountId: string;
}) {
  const [account, setAccount] = useState<StatementAccount | null>(null);
  const [transactions, setTransactions] = useState<StatementTransaction[]>(
    [],
  );
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState({ inflow: 0, outflow: 0, net: 0 });
  const [jars, setJars] = useState<StatementJar[]>([]);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<
    "all" | "income" | "expense" | "transfer"
  >("all");
  const [dateRange, setDateRange] = useState<DateRange>(null);

  const [jarFilter, setJarFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [minAmount, setMinAmount] = useState("");
  const [maxAmount, setMaxAmount] = useState("");
  const [page, setPage] = useState(1);
  const [cursorStack, setCursorStack] = useState<(string | null)[]>([null]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadJars() {
      try {
        const data = await apiFetch<StatementJar[]>("/api/v1/jars", {
          cache: "no-store",
        });
        if (!cancelled) {
          setJars(data);
        }
      } catch (err) {
        console.error("Failed to load jars for statement filter:", err);
      }
    }

    loadJars();

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function loadStatement() {
      setLoading(true);
      setError("");

      try {
        const params = new URLSearchParams({
          limit: String(PAGE_SIZE),
        });
        const currentCursor = cursorStack[page - 1] ?? null;
        if (currentCursor) params.set("cursor", currentCursor);
        if (search.trim()) params.set("search", search.trim());
        if (filter !== "all") params.set("type", filter);
        if (categoryFilter !== "all") params.set("category", categoryFilter);
        if (jarFilter !== "all") params.set("jar_id", jarFilter);
        if (dateRange) {
          params.set("from_date", dateRange.start);
          params.set("to_date", dateRange.end);
        }
        if (minAmount && Number.isFinite(Number(minAmount))) {
          params.set("min_amount", String(Math.round(Number(minAmount) * 100)));
        }
        if (maxAmount && Number.isFinite(Number(maxAmount))) {
          params.set("max_amount", String(Math.round(Number(maxAmount) * 100)));
        }
        const data = await apiFetch<StatementResponse>(
          `/api/v1/accounts/${accountId}/statement?${params.toString()}`,
          {
            method: "GET",
            headers: {
              Accept: "application/json",
            },
            cache: "no-store",
          },
        );

        if (cancelled) {
          return;
        }

        setAccount(data.account);
        setTransactions(data.transactions ?? []);
        setTotal(data.total ?? 0);
        setSummary(data.summary ?? { inflow: 0, outflow: 0, net: 0 });
        setNextCursor(data.next_cursor);
      } catch (err) {
        if (cancelled) {
          return;
        }

        console.error("Failed to load account statement:", err);
        setError(
          err instanceof ApiError
            ? err.message
            : "Failed to load account statement.",
        );
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadStatement();

    return () => {
      cancelled = true;
    };
  }, [accountId, page, cursorStack, search, filter, jarFilter, categoryFilter, minAmount, maxAmount, dateRange]);

  function resetPagination() {
    setPage(1);
    setCursorStack([null]);
  }

  function handlePageChange(nextPage: number) {
    if (nextPage > page) {
      if (!nextCursor) return;
      setCursorStack((prev) => {
        const copy = prev.slice(0, page);
        copy[page] = nextCursor;
        return copy;
      });
      setPage(nextPage);
      return;
    }
    if (nextPage < page) setPage(nextPage);
  }

  function handleJarFilter(value: string) {
    setJarFilter(value);
    resetPagination();
  }

  function handleCategoryFilter(value: string) {
    setCategoryFilter(value);
    resetPagination();
  }

  function handleMinAmount(value: string) {
    setMinAmount(value);
    resetPagination();
  }

  function handleMaxAmount(value: string) {
    setMaxAmount(value);
    resetPagination();
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  function handleSearch(value: string) {
    setSearch(value);
    resetPagination();
  }

  function handleFilter(
    value: "all" | "income" | "expense" | "transfer",
  ) {
    setFilter(value);
    resetPagination();
  }

  function handleDateRange(value: DateRange) {
    setDateRange(value);
    resetPagination();
  }

  if (loading) {
    return (
      <main className="min-h-screen bg-[#fffaf0]">
        <div className="mx-auto min-h-screen w-full max-w-md px-4 py-5">
          <div className="animate-pulse space-y-4">
            <div className="h-8 w-40 rounded-xl bg-black/5" />
            <div className="h-56 rounded-3xl bg-black/5" />
            <div className="h-12 rounded-2xl bg-black/5" />
            <div className="h-12 rounded-2xl bg-black/5" />
            <div className="h-24 rounded-2xl bg-black/5" />
            <div className="h-24 rounded-2xl bg-black/5" />
            <div className="h-24 rounded-2xl bg-black/5" />
          </div>
        </div>
      </main>
    );
  }

  if (error || !account) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#fffaf0] px-4">
        <div className="text-center">
          <p className="text-sm font-semibold text-error">
            {error || "Account not found."}
          </p>

          <Link
            href="/accounts"
            className="mt-4 inline-flex rounded-xl bg-black px-4 py-2 text-sm font-semibold text-white"
          >
            Back to Accounts
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#fffaf0] ">
      <div className="mx-auto w-full max-w-md px-4">
        <StatementHeader
          account={account}
          inflow={summary.inflow}
          outflow={summary.outflow}
          net={summary.net}
        />

        <StatementFilters
          search={search}
          filter={filter}
          jarFilter={jarFilter}
          categoryFilter={categoryFilter}
          minAmount={minAmount}
          maxAmount={maxAmount}
          dateRange={dateRange}
          jars={jars}
          onSearchChange={handleSearch}
          onFilterChange={handleFilter}
          onJarFilterChange={handleJarFilter}
          onCategoryFilterChange={handleCategoryFilter}
          onMinAmountChange={handleMinAmount}
          onMaxAmountChange={handleMaxAmount}
          onDateRangeChange={handleDateRange}
        />

        <StatementTransactionList transactions={transactions} />

        <StatementPagination
          page={page}
          totalPages={totalPages}
          total={total}
          pageSize={PAGE_SIZE}
          onPageChange={handlePageChange}
        />
      </div>
    </main>
  );
}
