function decimalParts(value) {
  const text = String(value ?? "0").trim();
  const match = /^([+-]?)(\d+)(?:\.(\d+))?$/.exec(text);
  if (!match) throw new TypeError(`Invalid decimal value: ${text}`);
  const fraction = match[3] ?? "";
  return { coefficient: BigInt(`${match[1]}${match[2]}${fraction}`), scale: fraction.length };
}

function decimalSum(values) {
  const parts = values.filter((value) => value !== null && value !== undefined).map(decimalParts);
  if (!parts.length) return "0";
  const scale = Math.max(...parts.map((part) => part.scale));
  const total = parts.reduce((sum, part) => sum + part.coefficient * (10n ** BigInt(scale - part.scale)), 0n);
  const negative = total < 0n;
  const digits = String(negative ? -total : total).padStart(scale + 1, "0");
  if (scale === 0) return `${negative ? "-" : ""}${digits}`;
  const integer = digits.slice(0, -scale);
  const fraction = digits.slice(-scale).replace(/0+$/, "");
  return `${negative ? "-" : ""}${integer}${fraction ? `.${fraction}` : ""}`;
}

export function filterTimesheetRows(rows, filters) {
  return rows.filter((row) =>
    (!filters.from || row.work_date >= filters.from)
    && (!filters.to || row.work_date <= filters.to)
    && (!filters.employeeId || row.employee_id === filters.employeeId)
    && (!filters.objectId || row.object_id === filters.objectId),
  );
}

export function sortNamedGroups(groups) {
  return [...groups].sort(([leftId, leftRows], [rightId, rightRows]) => {
    const leftName = String(leftRows[0]?.employee_name ?? "Сотрудник не указан");
    const rightName = String(rightRows[0]?.employee_name ?? "Сотрудник не указан");
    return leftName.localeCompare(rightName, "ru", { sensitivity: "base" }) || String(leftId).localeCompare(String(rightId));
  });
}

export function sortTimesheetRowsNewestFirst(rows) {
  return [...rows].sort((left, right) =>
    String(right.work_date ?? "").localeCompare(String(left.work_date ?? ""))
    || String(left.employee_name ?? "").localeCompare(String(right.employee_name ?? ""), "ru", { sensitivity: "base" })
    || String(left.id ?? "").localeCompare(String(right.id ?? "")),
  );
}

export function summarizeTimesheetRows(rows) {
  const recorded = rows.filter((row) => row.status === "RECORDED" && row.hours !== null && row.hours !== undefined);
  return {
    employeeCount: new Set(recorded.map((row) => row.employee_id).filter(Boolean)).size,
    hours: decimalSum(recorded.map((row) => row.hours)),
    amount: decimalSum(recorded.map((row) => row.amount)),
    rowsWithoutRate: recorded.filter((row) => row.rate === null || row.rate === undefined || row.amount === null || row.amount === undefined).length,
  };
}
