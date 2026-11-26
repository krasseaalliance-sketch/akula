"use client";

import Link from "next/link";
import { useState } from "react";
import { appPath } from "./paths";

export type ServiceMapObject = {
  id: string;
  name: string;
  description: string;
  image?: string;
  mark?: string;
  href?: string;
};

type ServiceCommandMapProps = {
  product: string;
  logo: string;
  tagline: string;
  description: string;
  objects: ServiceMapObject[];
  supportingTools?: ServiceMapObject[];
  loginHref?: string;
  registerHref?: string;
  centralHref?: string;
  availability?: string;
  showNodeDescriptions?: boolean;
};

const positions = [
  [50, 15], [18, 31], [82, 31], [10, 55], [90, 55], [22, 77], [78, 77], [37, 88], [63, 88], [50, 4],
];

// Keep connection endpoints in the exact same layout as the rendered nodes.
// Lead Hunter has two large side-by-side services rather than the default map.
const pairPositions = [[20, 50], [80, 50]];

// Constructive's approved six-node composition keeps three nodes on each side
// of the central logo, with no node above or below it.
const sixSidePositions = [
  [18, 31], [10, 61], [22, 79],
  [82, 31], [90, 61], [78, 79],
];
const sixSideNodePositions = [1, 3, 5, 2, 4, 6];

function getObjectPosition(index: number, objectCount: number) {
  if (objectCount === 2) return pairPositions[index % pairPositions.length];
  if (objectCount === 6) return sixSidePositions[index];
  return positions[index % positions.length];
}

function getObjectPositionClass(index: number, objectCount: number) {
  if (objectCount === 2) return `pair-${index}`;
  if (objectCount === 6) return `${sixSideNodePositions[index]}`;
  return `${index % positions.length}`;
}

export function ServiceCommandMap({ product, logo, tagline, description, objects, supportingTools = [], loginHref, registerHref, centralHref, availability, showNodeDescriptions = false }: ServiceCommandMapProps) {
  const [hovered, setHovered] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const active = objects.find((object) => object.id === (hovered ?? selected));

  return <main className="service-map-page">
    <div className="service-map-atmosphere" aria-hidden="true"><span /><span /><span /><span /><span /><i>0101 0010 · CORE::SYNC · Δ 0.001 · 1100 1010</i><i>∑(n·w) / Δt · NODE 0x04 · 1001 0011</i></div>
    <header className="service-map-header"><Link href="/">HUMAN INTERFACE</Link><span>{product} / SYSTEM MAP</span><span>56°01′ N · 92°52′ E</span></header>
    <section className="service-map-intro"><p>{tagline}</p><h1>{product}</h1><span>{description}</span></section>
    <section className={`service-map-board${active ? " has-active" : ""}`} aria-label={`${product}: интерактивная карта объекта`}>
      <svg className="service-map-links" viewBox="0 0 1000 760" preserveAspectRatio="none" fill="none" aria-hidden="true">
        <defs><filter id="service-map-glow"><feGaussianBlur stdDeviation="2.3" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter></defs>
        {objects.map((object, index) => {
          const [x, y] = getObjectPosition(index, objects.length);
          return <path key={object.id} className={active?.id === object.id ? "active" : ""} fill="none" d={`M500 375 C500 ${Math.round((375 + y * 7.6) / 2)} ${Math.round(x * 10)} ${Math.round((375 + y * 7.6) / 2)} ${Math.round(x * 10)} ${Math.round(y * 7.6)}`} />;
        })}
      </svg>
      {centralHref
        ? <Link className="service-map-core-logo" href={centralHref} aria-label={`Открыть ${product}`}><img src={appPath(logo)} alt={`${product} — логотип`} width={768} height={768} loading="eager" decoding="async" /></Link>
        : <div className="service-map-core-logo"><img src={appPath(logo)} alt={`${product} — логотип`} width={768} height={768} loading="eager" decoding="async" /></div>}
      <span className="service-map-core-label">{product}</span>
      {objects.map((object, index) => {
        const position = getObjectPositionClass(index, objects.length);
        const contents = <>
          <span className={`service-map-object-face${object.image ? " has-image" : ""}`}>{object.image ? <img src={appPath(object.image)} alt="" width={520} height={520} loading="eager" decoding="async" /> : <b>{object.mark ?? object.name.slice(0, 2)}</b>}</span>
          <strong>{object.name}</strong>
          {showNodeDescriptions && <small>{object.description}</small>}
        </>;
        const commonProps = {
          className: `service-map-object node-position-${position}${active?.id === object.id ? " is-active" : ""}`,
          onMouseEnter: () => setHovered(object.id),
          onMouseLeave: () => setHovered(null),
          onFocus: () => setHovered(object.id),
          onBlur: () => setHovered(null),
          onClick: () => setSelected((current) => current === object.id ? null : object.id),
        };
        return object.href
          ? <Link href={object.href} key={object.id} {...commonProps}>{contents}<span className="service-map-object-arrow" aria-hidden="true">↗</span></Link>
          : <button type="button" key={object.id} {...commonProps} aria-pressed={(selected ?? hovered) === object.id}>{contents}</button>;
      })}
    </section>
    {supportingTools.length > 0 && <section className="supporting-tools" aria-labelledby={`${product.toLowerCase()}-supporting-tools-title`}>
      <div className="supporting-tools-heading">
        <small id={`${product.toLowerCase()}-supporting-tools-title`}>ПОДДЕРЖИВАЮЩИЕ ИНСТРУМЕНТЫ</small>
        <p>Приложения, сайты и боты, которые помогают работе компонентов ЦМБ, но не являются компонентами модели</p>
      </div>
      <div className="supporting-tools-list">
        {supportingTools.map((tool) => <Link className="supporting-tool" href={tool.href ?? "#"} key={tool.id}>
          {tool.image ? <img src={appPath(tool.image)} alt="" width={64} height={64} loading="lazy" decoding="async" /> : <span aria-hidden="true">{tool.mark ?? tool.name.slice(0, 2)}</span>}
          <span><strong>{tool.name}</strong><small>{tool.description}</small></span><b aria-hidden="true">↗</b>
        </Link>)}
      </div>
    </section>}
    <section className={`service-map-description${active ? " is-visible" : ""}`} aria-live="polite">
      <small>{active ? `OBJECT / ${active.id.toUpperCase()}` : `SYSTEM / ${product}`}</small>
      <strong>{active?.name ?? product}</strong>
      <p>{active?.description ?? description}</p>
    </section>
    <nav className="service-map-actions" aria-label={`${product}: вход и регистрация`}>
      {loginHref && <Link className="service-map-login" href={loginHref}>Войти в {product}<span>↗</span></Link>}
      {registerHref && <Link className="service-map-register" href={registerHref}>Регистрация<span>↗</span></Link>}
      {availability && <span className="service-map-availability">{availability}</span>}
    </nav>
    <footer className="service-map-footer"><span>{objects.length.toString().padStart(2, "0")} OBJECTS</span><i /><span>{product} ECOSYSTEM</span></footer>
  </main>;
}
