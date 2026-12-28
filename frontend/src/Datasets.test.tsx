import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import {
  datasetDetail,
  datasetList,
  FakeUpload,
  interfacePage,
  json,
  mockApi,
  mockUploads,
  networkFailure,
  preview,
  profile,
  renderApp,
  withDatasets,
} from "@/test/helpers";

const LIST = "/api/v1/datasets?offset=0&limit=20";
const ONE = "/api/v1/datasets/d1";
const ROWS = `${ONE}/preview?offset=0&limit=50`;
const failure = (code: string, message: string, details: object[] = []) => ({
  error: { code, message, details, request_id: "r1" },
});

function mockDatasets(overrides: Parameters<typeof mockApi>[0] = {}) {
  return mockApi({
    "/api/v1/system/info": json(withDatasets),
    [LIST]: json(datasetList()),
    [ONE]: json(datasetDetail),
    [ROWS]: json(preview()),
    [`${ONE}/profile`]: json(profile),
    ...overrides,
  });
}

const csv = (name = "trial.csv", text = "a,b\n1,2\n") => new File([text], name);

async function choose(file: File) {
  await screen.findByText(/Up to 1 MB/);
  // applyAccept is off because a user can also pick a file the filter does not suggest.
  await userEvent.setup({ applyAccept: false }).upload(screen.getByLabelText("Dataset file"), file);
}

beforeEach(mockUploads);

describe("dataset explorer", () => {
  it("explains when the server does not offer datasets, and asks for none", async () => {
    const fetch = mockApi();
    renderApp("/datasets");
    expect(await screen.findByText("Datasets are turned off on this server")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Choose file" })).not.toBeInTheDocument();
    expect(fetch.mock.calls.some(([path]) => path.includes("/datasets"))).toBe(false);
  });

  it.each(["/datasets", "/datasets/d1"])("explains at %s that the demo has no backend", async (path) => {
    const fetch = mockApi({
      "/api/v1/health": interfacePage,
      "/api/v1/system/info": interfacePage,
    });
    renderApp(path);
    expect(await screen.findByText("Datasets are not available in this demo")).toBeVisible();
    expect(screen.getByText(/Run BayesCheck on your own computer/)).toBeVisible();
    expect(screen.queryByLabelText("Dataset file")).not.toBeInTheDocument();
    expect(fetch.mock.calls.some(([url]) => url.includes("/datasets"))).toBe(false);
  });

  it("shows an empty list with formats and limits", async () => {
    mockDatasets();
    renderApp("/datasets");
    expect(await screen.findByText(/No datasets yet/)).toBeVisible();
    expect(screen.getByText(/CSV, TSV, TXT or XLSX .* Up to 1 MB, 500 columns and 5,000,000 cells/)).toBeVisible();
  });

  it("says that it is loading", async () => {
    mockDatasets({ [LIST]: () => new Promise(() => {}) });
    renderApp("/datasets");
    expect(await screen.findByText("Loading datasets")).toBeVisible();
    expect(screen.queryByText(/No datasets yet/)).not.toBeInTheDocument();
  });

  it("lists datasets", async () => {
    mockDatasets({ [LIST]: json(datasetList([{ ...datasetDetail, name: "a.b.tsv" }])) });
    renderApp("/datasets");
    const link = await screen.findByRole("link", { name: "a.b.tsv" });
    expect(link).toHaveAttribute("href", "/datasets/d1");
    for (const name of ["TSV", "1,234", "3", "Ready", /^2 Jan 2026/]) {
      expect(screen.getByRole("cell", { name })).toBeVisible();
    }
  });

  it("pages through a long list", async () => {
    const page = (first: number) =>
      Array.from({ length: 20 }, (_, i) => ({ ...datasetDetail, id: `${first + i}`, name: `${first + i}.csv` }));
    mockDatasets({
      [LIST]: json(datasetList(page(1), 45)),
      "/api/v1/datasets?offset=20&limit=20": json(datasetList(page(21), 45)),
    });
    renderApp("/datasets");
    expect(await screen.findByText("Datasets 1–20 of 45")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Next datasets" }));
    expect(await screen.findByText("21.csv")).toBeVisible();
    expect(screen.getByText("Datasets 21–40 of 45")).toBeVisible();
  });

  it("reports a failure and recovers", async () => {
    mockDatasets({ [LIST]: json(failure("storage_unavailable", "Storage broke."), 503) });
    renderApp("/datasets");
    expect(await screen.findByText("Storage broke.")).toBeVisible();
    mockDatasets();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/No datasets yet/)).toBeVisible();
  });

  it("reports an unreachable API without showing a form or a number", async () => {
    mockApi({
      "/api/v1/health": networkFailure,
      "/api/v1/system/info": networkFailure,
    });
    renderApp("/datasets");
    expect(await screen.findByText("This information could not be loaded")).toBeVisible();
    expect(screen.queryByText("Upload a dataset")).not.toBeInTheDocument();
  });
});

describe("upload", () => {
  it("sends the file unchanged, shows progress and opens the dataset", async () => {
    mockDatasets();
    renderApp("/datasets");
    const file = csv("données 1.csv");
    await choose(file);
    const upload = FakeUpload.last;
    expect(upload.url).toBe("/api/v1/datasets/upload");
    expect(upload.body).toBe(file);
    expect(upload.headers).toMatchObject({
      "Content-Type": "application/octet-stream",
      "X-Filename": "donn%C3%A9es%201.csv",
    });
    expect(upload.timeout).toBe(600_000);

    upload.progress(40, 100);
    const bar = screen.getByRole("progressbar", { name: "Sending the file" });
    expect(bar).toHaveAttribute("aria-valuenow", "40");

    upload.sent();
    // The server gives no progress, so none is claimed, and it can no longer be cancelled.
    expect(screen.getByRole("progressbar", { name: "Checking the file" })).not.toHaveAttribute("aria-valuenow");
    expect(screen.queryByRole("button", { name: "Cancel" })).not.toBeInTheDocument();

    upload.respond(201, datasetDetail);
    expect(await screen.findByRole("heading", { level: 1, name: "trial.csv" })).toBeVisible();
  });

  it("can be cancelled while sending", async () => {
    mockDatasets();
    renderApp("/datasets");
    await choose(csv());
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(await screen.findByText(/was cancelled. Nothing was stored/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Choose file" })).toBeVisible();
  });

  it("lists what is wrong with a file and lets it be read differently", async () => {
    mockDatasets();
    renderApp("/datasets");
    await choose(csv());
    FakeUpload.last.respond(
      422,
      failure("inconsistent_rows", "This file could not be loaded.", [
        { field: "line 3", message: "Expected 2 values but found 5." },
      ]),
    );
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByText("trial.csv was not uploaded")).toBeVisible();
    expect(within(alert).getByText("line 3")).toBeVisible();
    expect(within(alert).getByText("Expected 2 values but found 5.")).toBeVisible();
    expect(screen.queryByLabelText("Text encoding")).not.toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText("Column separator"), "tab");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(FakeUpload.last.url).toBe("/api/v1/datasets/upload?delimiter=tab");
  });

  it("offers encodings only for an encoding problem", async () => {
    mockDatasets();
    renderApp("/datasets");
    await choose(csv());
    FakeUpload.last.respond(422, failure("invalid_encoding", "This file could not be loaded."));
    await userEvent.selectOptions(await screen.findByLabelText("Text encoding"), "windows-1252");
    expect(screen.queryByLabelText("Column separator")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(FakeUpload.last.url).toBe("/api/v1/datasets/upload?encoding=windows-1252");
    // A choice made for one file is not applied to the next.
    FakeUpload.last.respond(422, failure("empty_file", "This file could not be loaded."));
    expect(await screen.findByRole("button", { name: "Choose another file" })).toBeVisible();
    expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
    await userEvent.upload(screen.getByLabelText("Dataset file"), csv("next.csv"));
    expect(FakeUpload.last.url).toBe("/api/v1/datasets/upload");
  });

  const sheetRequired = failure("sheet_required", "This workbook has several worksheets.", [
    { field: "sheet 1", message: "Notes" },
    { field: "sheet 2", message: "Results (hidden)" },
  ]);

  it("asks which worksheet to load", async () => {
    mockDatasets();
    renderApp("/datasets");
    const file = csv("trial.XLSX");
    await choose(file);
    expect(FakeUpload.last.url).toBe("/api/v1/datasets/upload");
    FakeUpload.last.respond(422, sheetRequired);
    const group = await screen.findByRole("group", { name: "Choose a worksheet" });
    // Choosing is a normal step, not a failure.
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(within(group).getByRole("radio", { name: "Notes" })).toBeChecked();
    await userEvent.click(within(group).getByRole("radio", { name: "Results (hidden)" }));
    await userEvent.click(screen.getByRole("button", { name: "Load worksheet" }));
    expect(FakeUpload.last.url).toBe("/api/v1/datasets/upload?sheet=2");
    expect(FakeUpload.last.body).toBe(file);
    FakeUpload.last.respond(201, { ...datasetDetail, format: "xlsx" });
    expect(await screen.findByRole("heading", { level: 1, name: "trial.csv" })).toBeVisible();
  });

  it("offers the other worksheets when one cannot be loaded", async () => {
    mockDatasets();
    renderApp("/datasets");
    await choose(csv("trial.xlsx"));
    FakeUpload.last.respond(422, sheetRequired);
    await userEvent.click(await screen.findByRole("button", { name: "Load worksheet" }));
    FakeUpload.last.respond(
      422,
      failure("formulas_without_results", "This file could not be loaded.", [
        { field: "cell B2", message: "This formula has no saved result." },
      ]),
    );
    expect(await screen.findByText("cell B2")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Choose another worksheet" }));
    expect(screen.getByRole("radio", { name: "Notes" })).toBeChecked();

    // Another file has other worksheets.
    await userEvent.upload(screen.getByLabelText("Dataset file"), csv("next.xlsx"));
    expect(FakeUpload.last.url).toBe("/api/v1/datasets/upload");
    FakeUpload.last.respond(422, failure("empty_file", "This file could not be loaded."));
    expect(await screen.findByRole("button", { name: "Choose another file" })).toBeVisible();
    expect(screen.queryByRole("button", { name: /worksheet/ })).not.toBeInTheDocument();
  });

  it("does not send options for text files with a workbook", async () => {
    mockDatasets();
    renderApp("/datasets");
    await userEvent.click(await screen.findByText("Reading options for text files"));
    await userEvent.selectOptions(screen.getByLabelText("Column separator"), "tab");
    await choose(csv("trial.xlsx"));
    expect(FakeUpload.last.url).toBe("/api/v1/datasets/upload");
  });

  it.each([
    [csv("trial.xls"), /Only CSV, TSV, TXT and XLSX/],
    [csv("big.csv", "x".repeat(1_000_001)), /This file is 1 MB. The limit is 1 MB|too large/],
  ])("refuses an unsuitable file before sending it", async (file, message) => {
    mockDatasets();
    renderApp("/datasets");
    await choose(file);
    expect(await screen.findByText(message)).toBeVisible();
    expect(FakeUpload.all).toHaveLength(0);
  });

  it("accepts one dropped file", async () => {
    mockDatasets();
    renderApp("/datasets");
    const target = await screen.findByText("Drop a file here, or choose one");
    fireEvent.drop(target, { dataTransfer: { files: [csv("a.csv"), csv("b.csv")] } });
    expect(await screen.findByText("Upload one file at a time.")).toBeVisible();
    expect(FakeUpload.all).toHaveLength(0);
    fireEvent.drop(target, { dataTransfer: { files: [csv("a.csv")] } });
    expect(await screen.findByRole("progressbar")).toBeVisible();
    expect(FakeUpload.last.headers["X-Filename"]).toBe("a.csv");
  });

  it.each([
    ["a lost connection", (u: FakeUpload) => u.onerror?.(), /API is not responding/],
    ["a time limit", (u: FakeUpload) => u.ontimeout?.(), /took too long/],
    ["an error page from a proxy", (u: FakeUpload) => u.respond(502, "<html>"), /API is not responding/],
  ])("can be repeated after %s", async (_, fail, message) => {
    mockDatasets();
    renderApp("/datasets");
    await choose(csv());
    fail(FakeUpload.last);
    expect(await screen.findByText(message)).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(FakeUpload.all).toHaveLength(2);
  });
});

describe("dataset page", () => {
  it("summarises the dataset and its warnings", async () => {
    const warning = {
      code: "leading_zeros",
      message: "Kept as text.",
      count: 23,
      column: "id",
      rows: [1, 2],
      lines: [],
    };
    const skipped = { ...warning, column: null, message: "Skipped.", count: 1, rows: [], lines: [7] };
    mockDatasets({ [ONE]: json({ ...datasetDetail, warnings: [warning, skipped] }) });
    renderApp("/datasets/d1");
    const summary = await screen.findByRole("region", { name: "Summary" });
    for (const text of ["1,234", "56", "48.6 kB", "UTF-8", "Semicolon", "abc123"]) {
      expect(within(summary).getByText(text)).toBeInTheDocument();
    }
    expect(screen.getByText("Things to check (2)")).toBeVisible();
    expect(screen.getByText("Rows 1, 2 and 21 more")).toBeVisible();
    expect(screen.getByText("Line 7")).toBeVisible();
    const breadcrumb = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(breadcrumb).getByRole("link", { name: "Dataset Explorer" })).toBeVisible();
  });

  it("describes a workbook in its own terms", async () => {
    const workbook = {
      ...datasetDetail,
      name: "trial.xlsx",
      format: "xlsx",
      encoding: null,
      delimiter: null,
      sheet: 2,
      sheet_name: "Results",
      warnings: [
        { code: "merged_cells", message: "Merged.", count: 1, column: null, rows: [], lines: [7] },
      ],
    };
    mockDatasets({ [ONE]: json(workbook) });
    renderApp("/datasets/d1");
    expect(await screen.findByText("Results (number 2)")).toBeInTheDocument();
    expect(screen.queryByText("Text encoding")).not.toBeInTheDocument();
    expect(screen.queryByText("Column separator")).not.toBeInTheDocument();
    expect(screen.getByText("Spreadsheet row 7")).toBeVisible();
    expect(await screen.findByText(/as the workbook stores them/)).toBeVisible();
  });

  it("shows cells as they are in the file and marks missing ones", async () => {
    mockDatasets();
    renderApp("/datasets/d1");
    const table = await screen.findByRole("table");
    const [, first, second] = within(table).getAllByRole("row");
    const cells = within(first!).getAllByRole("cell").map((cell) => cell.textContent);
    expect(cells).toEqual(["007", " 1.50", "None"]);
    const missing = within(second!).getAllByRole("cell").map((cell) => cell.textContent);
    expect(missing).toEqual(["008", "NA (missing)", "blank"]);
  });

  it("changes pages and the number of rows", async () => {
    const page = (offset: number, limit: number) => ({
      [`${ONE}/preview?offset=${offset}&limit=${limit}`]: json(
        preview({
          offset,
          limit,
          rows: [{ number: offset + 1, cells: [`first of ${offset}`, "", ""], missing: [], truncated: [] }],
        }),
      ),
    });
    mockDatasets({ ...page(0, 50), ...page(50, 50), ...page(1200, 50), ...page(1000, 500), ...page(1200, 25) });
    renderApp("/datasets/d1");
    expect(await screen.findByText("Rows 1–50 of 1,234")).toBeVisible();
    const options = within(screen.getByLabelText("Rows per page")).getAllByRole("option");
    expect(options.map((option) => option.textContent)).toEqual(["25", "50", "100", "500"]);

    await userEvent.click(screen.getByRole("button", { name: "Next rows" }));
    expect(await screen.findByText("first of 50")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Last rows" }));
    expect(await screen.findByText("first of 1200")).toBeVisible();
    expect(screen.getByText("Rows 1,201–1,234 of 1,234")).toBeVisible();
    expect(screen.getByRole("button", { name: "Next rows" })).toHaveAttribute("aria-disabled", "true");

    await userEvent.selectOptions(screen.getByLabelText("Rows per page"), "500");
    expect(await screen.findByText("first of 1000")).toBeVisible();
  });

  it("shows wide datasets a few columns at a time", async () => {
    const names = Array.from({ length: 60 }, (_, i) => `c${i + 1}`);
    mockDatasets({
      [ROWS]: json(
        preview({
          columns: names.map((name) => ({ name, kind: "text" })),
          rows: [{ number: 1, cells: names.map((n) => `${n} value`), missing: [26], truncated: [25] }],
        }),
      ),
    });
    renderApp("/datasets/d1");
    expect(await screen.findByText("c25 value")).toBeVisible();
    expect(screen.queryByText("c26 value")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Next columns" }));
    expect(screen.getByText(/c26 value/)).toBeVisible();
    expect(screen.getByText("Only the first 9 characters are shown")).toBeVisible();
    expect(screen.getByText("c27 value")).toHaveTextContent("c27 value (missing)");
  });

  it("shows the profile of every kind of column", async () => {
    mockDatasets();
    renderApp("/datasets/d1?view=columns");
    const card = async (name: string) =>
      within(await screen.findByRole("region", { name: `Column ${name}` }));
    const value = (scope: Awaited<ReturnType<typeof card>>, label: string) =>
      scope.getByText(label, { selector: "dt" }).nextElementSibling?.textContent;

    const score = await card("score");
    expect(value(score, "Values")).toBe("2");
    expect(value(score, "Missing")).toBe("8 (80%)");
    expect(value(score, "Distinct")).toBe("2");
    expect(value(score, "Mean")).toBe("1,234.57");
    expect(value(score, "Zeros")).toBe("1");
    expect(value(score, "Negative values")).toBe("3");
    expect(value(score, "Skewness")).toBe("Not availableAt least 3 values are needed.");

    const arm = await card("arm");
    expect(value(arm, "Missing")).toBe("1 (<0.1%)");
    const items = arm.getAllByRole("listitem").map((item) => item.textContent);
    expect(items).toEqual(["control7 (70%)", "treated1 (10%)"]);
    expect(arm.getByText("2 other values occur in 2 rows.")).toBeVisible();

    const when = await card("when");
    expect(value(when, "Earliest")).toBe("2026-01-01T01:00+05:30");
    expect(value(when, "Range")).toBe("1 day 4 hours");
    expect((await card("ok")).getByText("(40%)", { exact: false })).toBeVisible();
    expect(value(await card("note"), "Longest value")).toBe("1,200 characters");
    expect((await card("unused")).getByText(/Every value in this column is missing/)).toBeVisible();
  });

  it("finds a column in a wide dataset", async () => {
    const text = profile.columns[4]!;
    const columns = Array.from({ length: 50 }, (_, i) => ({ ...text, name: `Column ${i + 1}` }));
    mockDatasets({ [`${ONE}/profile`]: json({ rows: 10, columns }) });
    renderApp("/datasets/d1?view=columns");
    expect(await screen.findByText("Columns 1–20 of 50")).toBeVisible();
    await userEvent.type(screen.getByLabelText("Find a column"), "column 42");
    expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual(["Column 42"]);
    await userEvent.type(screen.getByLabelText("Find a column"), "x");
    expect(screen.getByText(/No column has a name like this/)).toBeVisible();
  });

  it("ranks columns by missing values", async () => {
    mockDatasets();
    renderApp("/datasets/d1");
    await userEvent.click(await screen.findByRole("link", { name: "Missing values" }));
    const card = within(await screen.findByRole("region", { name: "Missing values by column" }));
    expect(card.getByText(/3 of 6 columns have missing values/)).toBeVisible();
    expect(card.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "unused10 (100%)",
      "score8 (80%)",
      "arm1 (<0.1%)",
    ]);
  });

  it("deletes only after confirmation", async () => {
    const fetch = mockDatasets({ [`DELETE ${ONE}`]: () => new Response(null, { status: 204 }) });
    const deletions = () => fetch.mock.calls.filter(([, options]) => options?.method === "DELETE");
    renderApp("/datasets/d1");
    await userEvent.click(await screen.findByRole("button", { name: "Delete" }));
    const dialog = screen.getByRole("alertdialog", { name: "Delete this dataset?" });
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Delete" })).toHaveFocus();
    expect(deletions()).toHaveLength(0);

    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete dataset" }));
    expect(await screen.findByText("trial.csv and its files were deleted.")).toBeVisible();
    expect(deletions()).toHaveLength(1);
  });

  it("keeps the dataset on screen when deleting fails", async () => {
    mockDatasets({ [`DELETE ${ONE}`]: json(failure("storage_unavailable", "Storage broke."), 503) });
    renderApp("/datasets/d1");
    await userEvent.click(await screen.findByRole("button", { name: "Delete" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete dataset" }));
    expect(await screen.findByText("Storage broke.")).toBeVisible();
    expect(screen.getByRole("alertdialog")).toBeVisible();
  });

  it("says when a dataset does not exist", async () => {
    mockDatasets({ [ONE]: json(failure("dataset_not_found", "Gone."), 404) });
    renderApp("/datasets/d1");
    expect(await screen.findByRole("heading", { level: 1, name: "Dataset not found" })).toBeVisible();
    expect(screen.getByRole("link", { name: "Go to your datasets" })).toHaveAttribute("href", "/datasets");
  });

  it("reports a preview that cannot be read, but keeps the rest", async () => {
    mockDatasets({ [ROWS]: json(failure("storage_unavailable", "The stored file has changed."), 503) });
    renderApp("/datasets/d1");
    expect(await screen.findByText("The stored file has changed.")).toBeVisible();
    expect(screen.getByRole("region", { name: "Summary" })).toBeVisible();
  });
});
