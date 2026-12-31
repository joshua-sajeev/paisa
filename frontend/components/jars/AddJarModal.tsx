"use client";

import { useState } from "react";

import { CloseFill } from "@material-symbols-svg/react/icons/close";

import { ApiError, apiFetch } from "@/lib/api";

type Props = {
  open: boolean;
  hasActiveJars: boolean;
  onCloseAction: () => void;
  onCreatedAction: () => void;
};

type CreateJarData = {
  name: string;
  allocation_value?: number;
  icon_key?: string;
};

export default function AddJarModal({
  open,
  hasActiveJars,
  onCloseAction,
  onCreatedAction,
}: Props) {
  const [name, setName] = useState("");
  const [allocationValue, setAllocationValue] = useState("");
  const [iconKey, setIconKey] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (!open) {
    return null;
  }

  async function handleSubmit() {
    const trimmedName = name.trim();
    const trimmedIconKey = iconKey.trim();

    if (!trimmedName || submitting) {
      return;
    }

    let value: number | undefined;

    if (hasActiveJars) {
      const enteredValue = Number(allocationValue);

      if (!Number.isInteger(enteredValue) || enteredValue < 1) {
        setError("Enter a whole percentage from 1 to 99.");
        return;
      }

      if (enteredValue > 99) {
        setError("Percentage cannot be greater than 99.");
        return;
      }

      value = enteredValue;
    }

    setSubmitting(true);
    setError("");

    const data: CreateJarData = {
      name: trimmedName,
    };

    if (value !== undefined) {
      data.allocation_value = value;
    }

    if (trimmedIconKey) {
      data.icon_key = trimmedIconKey;
    }

    try {
      const result = await apiFetch<unknown>("/api/v1/jars", {
        method: "POST",
        body: JSON.stringify(data),
      });

      if (!result) {
        setError("Unable to create jar.");
        setSubmitting(false);
        return;
      }

      setName("");
      setAllocationValue("");
      setIconKey("");
      setSubmitting(false);

      onCreatedAction();
      onCloseAction();
    } catch (error) {
      console.error("Failed to create jar:", error);

      setError(
        error instanceof ApiError
          ? error.message
          : "Unable to connect to the server.",
      );
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-[100] flex items-end justify-center bg-black/30 backdrop-blur-sm"
      onClick={onCloseAction}
    >
      <div
        className="w-full max-w-2xl rounded-t-3xl bg-white p-5 shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        {/* Header */}
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-xl font-bold text-on-surface">
            Add Jar
          </h2>

          <button
            type="button"
            onClick={onCloseAction}
            className="flex h-10 w-10 items-center justify-center rounded-full transition hover:bg-surface-container"
            aria-label="Close"
          >
            <CloseFill width={20} height={20} />
          </button>
        </div>

        {/* Jar Name */}
        <label
          htmlFor="jar-name"
          className="mb-1 block text-sm font-semibold text-on-surface"
        >
          Jar name
        </label>

        <input
          id="jar-name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="e.g. Necessities"
          className="mb-4 w-full rounded-xl bg-surface-container-lowest px-4 py-3 text-on-surface outline-none ring-1 ring-outline-variant/50 transition focus:ring-2 focus:ring-primary"
        />

        {/* Allocation Value */}
        {hasActiveJars && (
          <>
            <label
              htmlFor="allocation-value"
              className="mb-1 block text-sm font-semibold text-on-surface"
            >
              Percentage
            </label>

            <div className="relative mb-4">
              <input
                id="allocation-value"
                type="number"
                min="1"
                max="99"
                step="1"
                value={allocationValue}
                onChange={(event) =>
                  setAllocationValue(event.target.value)
                }
                placeholder="e.g. 30"
                className="w-full rounded-xl bg-surface-container-lowest py-3 pl-4 pr-12 text-on-surface outline-none ring-1 ring-outline-variant/50 transition focus:ring-2 focus:ring-primary"
              />

              <span className="pointer-events-none absolute right-4 top-1/2 -translate-y-1/2 text-sm font-semibold text-secondary">
                %
              </span>
            </div>
          </>
        )}

        {/* Icon Key */}
        <label
          htmlFor="jar-icon-key"
          className="mb-1 block text-sm font-semibold text-on-surface"
        >
          Icon key
          <span className="ml-1 font-normal text-secondary">
            Optional
          </span>
        </label>

        <input
          id="jar-icon-key"
          type="text"
          value={iconKey}
          onChange={(event) => setIconKey(event.target.value)}
          placeholder="e.g. necessities"
          className="mb-5 w-full rounded-xl bg-surface-container-lowest px-4 py-3 text-on-surface outline-none ring-1 ring-outline-variant/50 transition focus:ring-2 focus:ring-primary"
        />

        {/* Error */}
        {error && (
          <p className="mb-4 text-sm font-medium text-error">
            {error}
          </p>
        )}

        {/* Submit */}
        <button
          type="button"
          onClick={handleSubmit}
          disabled={!name.trim() || submitting}
          className="w-full rounded-xl bg-[#2563eb] py-3 font-semibold text-white transition active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50"
        >
          {submitting ? "Creating..." : "Create Jar"}
        </button>
      </div>
    </div>
  );
}
