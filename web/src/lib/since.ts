// "Today" = listed in the last 24 hours, "This week" = the last 7 days (rolling, UTC). Rounded down to 5 minutes so
// requests in the same window share one cached API answer.
export function sinceHours(hours: number, now = Date.now()): string {
  const t = now - hours * 3_600_000;
  return new Date(t - (t % 300_000)).toISOString();
}
