"use client";
// The one highlight idea (DESIGN.md section 4): jobs listed since the visitor's previous visit get their date in
// "fresh ink". The visit time stays in this browser (localStorage); nothing is sent anywhere.
import { useEffect } from "react";

const LAST = "dataijob:lastVisit";   // when this browser last opened the site
const PREV = "dataijob:prevVisit";   // the visit before this session, kept for the whole session

export function FreshInk() {
  useEffect(() => {
    let prev: string | null;
    try {
      prev = sessionStorage.getItem(PREV);
      if (prev === null) {
        prev = localStorage.getItem(LAST) ?? "";
        sessionStorage.setItem(PREV, prev);
        localStorage.setItem(LAST, new Date().toISOString());
      }
    } catch {
      return;                                   // storage blocked: no highlight, nothing breaks
    }
    const since = prev ? Date.parse(prev) : NaN;
    if (Number.isNaN(since)) return;            // first visit: nothing is "new since last time"
    document.querySelectorAll<HTMLElement>("[data-listed]").forEach((el) => {
      if (Date.parse(el.dataset.listed!) > since) el.classList.add("is-fresh");
    });
  });
  return null;
}
