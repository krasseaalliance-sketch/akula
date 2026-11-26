export type TimesheetFilter = { from: string; to: string; employeeId: string; objectId: string };
export type TimesheetModelRow = {
  id?: string;
  work_date: string;
  employee_name?: string | null;
  employee_id: string | null;
  object_id: string | null;
  hours: string | number | null;
  rate: string | number | null;
  amount: string | number | null;
  status: string;
};
export function filterTimesheetRows<T extends TimesheetModelRow>(rows: T[], filters: TimesheetFilter): T[];
export function sortNamedGroups<T extends readonly [string, TimesheetModelRow[]]>(groups: T[]): T[];
export function sortTimesheetRowsNewestFirst<T extends TimesheetModelRow>(rows: T[]): T[];
export function summarizeTimesheetRows(rows: TimesheetModelRow[]): {
  employeeCount: number;
  hours: string;
  amount: string;
  rowsWithoutRate: number;
};
