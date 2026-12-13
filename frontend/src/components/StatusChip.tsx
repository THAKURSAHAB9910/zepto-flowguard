import React from "react";
import type { CompatibilityClass, ProvenanceStatus } from "../types";

export function compatChipClass(cls: CompatibilityClass): string {
  switch (cls) {
    case "BREAKING":
      return "chip chip-error";
    case "CONDITIONAL":
      return "chip chip-warning";
    case "UNKNOWN":
      return "chip chip-neutral";
    case "FULLY_COMPATIBLE":
    case "BACKWARD_COMPATIBLE":
    case "FORWARD_COMPATIBLE":
      return "chip chip-success";
    default:
      return "chip chip-neutral";
  }
}

export function provenanceChipClass(prov: ProvenanceStatus): string {
  if (prov === "CONFIRMED") return "chip chip-purple";
  if (prov === "INFERRED") return "chip chip-warning";
  return "chip chip-neutral";
}

export function riskChipClass(band: string): string {
  if (band === "GATED") return "chip chip-warning";
  if (band === "CRITICAL" || band === "HIGH") return "chip chip-error";
  if (band === "MEDIUM") return "chip chip-warning";
  return "chip chip-success";
}

export const CompatChip: React.FC<{ value: CompatibilityClass }> = ({ value }) => (
  <span className={compatChipClass(value)}>{value}</span>
);

export const ProvenanceChip: React.FC<{ value: ProvenanceStatus }> = ({ value }) => (
  <span className={provenanceChipClass(value)}>{value}</span>
);
