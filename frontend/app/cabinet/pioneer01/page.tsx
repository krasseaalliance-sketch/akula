"use client";

import { useEffect } from "react";
import { appPath } from "../../paths";

export type PioneerSlot = "pioneer01" | "pioneer02" | "pioneer03" | "pioneer04";

export default function Pioneer01CabinetPage({
  slot = "pioneer01",
}: {
  slot?: PioneerSlot;
}) {
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const preview =
      process.env.NODE_ENV !== "production" && params.get("preview") === "1"
        ? "&preview=1"
        : "";
    window.location.replace(
      appPath(`/customer?scope=${encodeURIComponent(slot)}${preview}`),
    );
  }, [slot]);

  return (
    <main className="customer-app cabinet-shell">
      <div className="cabinet-wrap">
        <section className="cabinet-panel">
          <p className="cabinet-kicker">SCOUT / {slot.toUpperCase()}</p>
          <h1>Открываем рабочий кабинет</h1>
          <p>
            Эта ссылка переведена на живой кабинет Scout, чтобы пионер видел
            только свои кампании и рабочие кнопки.
          </p>
        </section>
      </div>
    </main>
  );
}
