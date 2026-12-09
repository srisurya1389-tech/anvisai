import { useEffect, useState } from "react";
import { api } from "../api";

/** Loads an access-controlled image with the bearer token (img tags cannot send headers). */
export function AuthImage({ url, alt, className = "" }: { url: string; alt: string; className?: string }) {
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;
    setFailed(false);
    const requestPath = url.startsWith("/api/") ? url.slice(4) : url;
    api.get(requestPath, { responseType: "blob" })
      .then((r) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(r.data);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (!cancelled) {
          setSrc(null);
          setFailed(true);
        }
      });
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url]);

  if (failed) {
    return (
      <div role="img" aria-label={`${alt} unavailable`} className={`flex items-center justify-center bg-subtle text-xs text-ink-subtle ${className}`}>
        Image unavailable
      </div>
    );
  }
  if (!src) {
    return (
      <div role="status" className={`flex items-center justify-center bg-subtle text-xs text-ink-subtle ${className}`}>
        Loading image…
      </div>
    );
  }
  return <img alt={alt} src={src} loading="lazy" decoding="async" className={className} />;
}
