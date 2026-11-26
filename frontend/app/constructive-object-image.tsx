"use client";

import { useState } from "react";

export function ConstructiveObjectImage({ src, alt, className, loading = "lazy" }: {
  src: string;
  alt: string;
  className?: string;
  loading?: "eager" | "lazy";
}) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  if (failedSrc === src) {
    return <div className={`${className ?? ""} constructive-object-image-fallback`.trim()} role="img" aria-label={`${alt}. Фото объекта не добавлено.`}>
      <span>Фото объекта не добавлено</span>
    </div>;
  }
  return <img className={className} src={src} alt={alt} loading={loading} onError={() => setFailedSrc(src)} />;
}
