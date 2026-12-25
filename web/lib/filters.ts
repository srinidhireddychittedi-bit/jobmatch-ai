import { splitList } from "./format.ts";
import type { SearchFilters } from "./types.ts";

/** The search form's filters. null means the person hasn't touched that filter. */
export type FilterForm = {
  locations: string | null;
  remoteTypes: string[] | null;
  seniorities: string[] | null;
  salaryFloor: string | null;
  includeUnknownSalary: boolean | null;
  postedWithinDays: string | null;
};

export const UNTOUCHED: FilterForm = {
  locations: null,
  remoteTypes: null,
  seniorities: null,
  salaryFloor: null,
  includeUnknownSalary: null,
  postedWithinDays: null,
};

const number = (text: string): number | null => (text ? Number(text) : null);

/**
 * Only the filters the person touched. The API lets every filter it is sent override the one
 * it read from the typed words, so sending an untouched filter's empty default would drop
 * "remote" or "over 70k". A filter changed back to empty is sent, and clears the one read.
 */
export function chosenFilters(form: FilterForm): Partial<SearchFilters> {
  const filters: Partial<SearchFilters> = {};
  if (form.locations !== null) filters.locations = splitList(form.locations);
  if (form.remoteTypes !== null) filters.remote_types = form.remoteTypes;
  if (form.seniorities !== null) filters.seniorities = form.seniorities;
  if (form.salaryFloor !== null) filters.salary_floor = number(form.salaryFloor);
  if (form.includeUnknownSalary !== null) {
    filters.include_unknown_salary = form.includeUnknownSalary;
  }
  if (form.postedWithinDays !== null) filters.posted_within_days = number(form.postedWithinDays);
  return filters;
}
