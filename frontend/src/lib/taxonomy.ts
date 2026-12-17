// The site's vocabulary comes from the backend taxonomy (frontend/src/taxonomy.json, exported by
// `python -m dataijob.core.taxonomy --export`): URLs use slugs, the API uses keys.
import tax from "@/taxonomy.json";

export type Term = { key: string; slug: string; label: string };

export const ROLES: Term[] = tax.roles;
export const SENIORITY: Term[] = tax.seniority;
export const REGIONS: Term[] = tax.regions;

export const WORK_MODES: Term[] = [
  { key: "remote", slug: "remote", label: "Remote" },
  { key: "hybrid", slug: "hybrid", label: "Hybrid" },
  { key: "onsite", slug: "onsite", label: "On-site" },
];

export const bySlug = (terms: Term[], slug: string | undefined) => terms.find((t) => t.slug === slug);
export const byKey = (terms: Term[], key: string | null | undefined) => terms.find((t) => t.key === key);

// Job families: the brief's colour layer (DESIGN.md section 3). Class names map to .fam-* in globals.css.
export type Family = "an" | "en" | "sc" | "ml" | "pr";
const FAMILY: Record<string, Family> = {
  data_analyst: "an", bi_analytics_engineer: "an",
  data_engineer: "en",
  data_scientist: "sc", research_scientist: "sc",
  ml_engineer: "ml", ai_llm_engineer: "ml", mlops_ml_platform: "ml",
  data_ai_product_manager: "pr", data_ai_leadership: "pr",
};
export const familyOf = (role: string | null | undefined): Family => (role && FAMILY[role]) || "en";

export const FAMILY_BLURB: Record<Family, string> = {
  an: "Analysis, dashboards and BI",
  en: "Pipelines, warehouses and data platforms",
  sc: "Modelling, experiments and research",
  ml: "Building and running ML and AI systems",
  pr: "Products and teams in data and AI",
};
