import React from "react";

/** Shown instead of an empty state when data could not be loaded. */
export function LoadError({ what, onRetry }: { what: string; onRetry: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-6 text-center">
      <p className="text-sm font-medium text-red-800">Could not load {what}</p>
      <p className="mt-1 text-xs text-red-700">
        Check that the API is running, then try again.
      </p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 rounded-lg border border-red-200 bg-white px-3 py-1.5 text-xs font-medium text-red-800 hover:bg-red-100"
      >
        Retry
      </button>
    </div>
  );
}
