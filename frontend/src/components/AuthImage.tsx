import { useEffect, useState } from "react";
import { api } from "../api";

/** Loads an access-controlled image with the bearer token (img tags cannot send headers). */
export function AuthImage({ url, alt, className = "" }: { url: string; alt: string; className?: string }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;
    const requestPath = url.startsWith("/api/") ? url.slice(4) : url;
    api.get(requestPath, { responseType: "blob" })
      .then((r) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(r.data);
        setSrc(objectUrl);
      })
      .catch(() => setSrc(null));
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url]);
  if (!src) return <div className={`flex items-center justify-center bg-subtle text-xs text-ink-subtle ${className}`}>Loading image…</div>;
  return <img alt={alt} src={src} className={className} />;
}
