"use client";

import { useState } from "react";
import {
  type ColumnDef, type SortingState, flexRender, getCoreRowModel, getFilteredRowModel,
  getPaginationRowModel, getSortedRowModel, useReactTable,
} from "@tanstack/react-table";
import { ArrowDownUp, ChevronLeft, ChevronRight, Search } from "lucide-react";
import type { Row } from "@/lib/types";
import { label } from "@/lib/view";

export function DataTable({ rows, columns, onSelect, search = true, scrollLabel }: {
  rows: Row[]; columns: string[]; onSelect?: (row: Row) => void; search?: boolean; scrollLabel?: string;
}) {
  const [query, setQuery] = useState("");
  const [sorting, setSorting] = useState<SortingState>([]);
  const definitions: ColumnDef<Row>[] = columns.map((key) => ({
    id: key, header: label(key), accessorFn: (row) => row[key] ?? "",
    cell: ({ row }) => {
      const value = row.original[key];
      if (value === null || value === undefined || value === "") return <span className="muted">—</span>;
      if (key === "patient_id" && onSelect)
        return <button className="text-link" onClick={() => onSelect(row.original)}>{value}</button>;
      if (key === "category" && typeof value === "string") return label(value);
      if (key === "account_balance" && typeof value === "number") return value.toFixed(2);
      if (key === "change") return <span className="pill green">{value}</span>;
      return value;
    },
  }));
  // TanStack Table manages table state internally.
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: rows, columns: definitions, state: { globalFilter: query, sorting },
    onSortingChange: setSorting, initialState: { pagination: { pageSize: 8 } },
    getCoreRowModel: getCoreRowModel(), getFilteredRowModel: getFilteredRowModel(),
    getSortedRowModel: getSortedRowModel(), getPaginationRowModel: getPaginationRowModel(),
  });
  const displayed = table.getRowModel().rows;
  return <div className="table-block">
    {search && <label className="search"><Search size={16} /><input placeholder="Search records…" aria-label="Search records" value={query} onChange={(e) => setQuery(e.target.value)} /></label>}
    {scrollLabel && <p className="table-hint muted">Scroll horizontally to view all columns on smaller screens.</p>}
    <div className="table-scroll" role={scrollLabel ? "region" : undefined}
      aria-label={scrollLabel} tabIndex={scrollLabel ? 0 : undefined}><table>
      <thead>{table.getHeaderGroups().map((group) => <tr key={group.id}>{group.headers.map((header) =>
        <th key={header.id} scope="col"><button onClick={header.column.getToggleSortingHandler()}>
          {flexRender(header.column.columnDef.header, header.getContext())}<ArrowDownUp size={12} />
        </button></th>)}</tr>)}</thead>
      <tbody>{displayed.map((row) => <tr key={row.id}>{row.getVisibleCells().map((cell) =>
        <td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>)}</tr>)}
        {!displayed.length && <tr><td colSpan={columns.length} className="muted">No matching records.</td></tr>}
      </tbody>
    </table></div>
    <div className="pagination"><span>{table.getFilteredRowModel().rows.length} records · Page {table.getState().pagination.pageIndex + 1} of {Math.max(1, table.getPageCount())}</span>
      <div><button className="icon-btn" aria-label="Previous page" disabled={!table.getCanPreviousPage()} onClick={() => table.previousPage()}><ChevronLeft size={16} /></button>
      <button className="icon-btn" aria-label="Next page" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}><ChevronRight size={16} /></button></div>
    </div>
  </div>;
}
