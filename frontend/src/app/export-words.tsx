import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { actorHeaders } from "./api";

export function ExportWords({ label }: { label: string }) {
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  async function download() {
    setBusy(true);
    try {
      const r = await fetch("/api/v1/export", {
        headers: actorHeaders(),
        redirect: "error",
      });
      if (!r.ok || !r.headers.get("content-type")?.includes("application/json"))
        throw Error("Could not export vocabulary.");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await r.blob());
      a.download = "kotoba-words.json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      await client.invalidateQueries({
        predicate: (q) => String(q.queryKey[0]).startsWith("lineage?"),
      });
    } finally {
      setBusy(false);
    }
  }
  return (
    <button type="button" disabled={busy} onClick={download}>
      {busy ? "Exporting…" : label}
    </button>
  );
}
