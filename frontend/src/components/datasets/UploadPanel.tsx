import { CircleAlert, FileUp } from "lucide-react";
import { useEffect, useId, useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router";

import { SheetChooser, sheetsIn, type Sheet } from "@/components/datasets/SheetChooser";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { useUploadDataset } from "@/hooks/useDatasets";
import { ApiError, type ReadingChoices } from "@/services/api";
import type { UploadLimits } from "@/types/api";
import { cn } from "@/utils/cn";
import { formatBytes, formatCount } from "@/utils/format";

const EXTENSIONS = [".csv", ".tsv", ".txt", ".xlsx"];
const NO_CHOICES: ReadingChoices = { encoding: "", delimiter: "", sheet: "" };
const ENCODING_PROBLEMS = ["invalid_encoding", "encoding_conflict"];
const DELIMITER_PROBLEMS = ["ambiguous_delimiter", "inconsistent_rows", "malformed_quotes"];
const TEMPORARY_PROBLEMS = [
  "unreachable",
  "upload_timeout",
  "upload_interrupted",
  "storage_unavailable",
  "storage_full",
  "internal_error",
];

type State =
  | { step: "idle" }
  | { step: "sending"; file: File; sent: number }
  | { step: "choosing"; file: File }
  | { step: "failed"; file: File; error: ApiError };

const isWorkbook = (file: File) => file.name.toLowerCase().endsWith(".xlsx");

/** Finds problems that are certain before anything is sent. The API checks everything again. */
function problemWith(file: File, limits: UploadLimits | undefined): ApiError | null {
  if (!EXTENSIONS.some((extension) => file.name.toLowerCase().endsWith(extension))) {
    return new ApiError(
      "Only CSV, TSV, TXT and XLSX files can be uploaded. Save another kind of spreadsheet as XLSX or CSV first.",
      "unsupported_type",
    );
  }
  if (limits && file.size > limits.max_upload_bytes) {
    return new ApiError(
      `This file is ${formatBytes(file.size)}. The limit is ${formatBytes(limits.max_upload_bytes)}.`,
      "too_large",
    );
  }
  return null;
}

export function UploadPanel({ limits }: { limits: UploadLimits | undefined }) {
  const [state, setState] = useState<State>({ step: "idle" });
  const [choices, setChoices] = useState(NO_CHOICES);
  /** The worksheets of the current file, once the API has listed them. */
  const [sheets, setSheets] = useState<Sheet[]>([]);
  const [dragging, setDragging] = useState(false);
  const [notice, setNotice] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const abort = useRef<AbortController>(null);
  const upload = useUploadDataset();
  const navigate = useNavigate();

  // The button that was pressed disappears when the step changes, so focus moves to the panel.
  const step = state.step;
  const previousStep = useRef(step);
  useEffect(() => {
    if (previousStep.current !== step) panel.current?.focus();
    previousStep.current = step;
  }, [step]);

  // A file dropped beside the target would otherwise replace the page.
  useEffect(() => {
    const ignore = (event: Event) => event.preventDefault();
    window.addEventListener("dragover", ignore);
    window.addEventListener("drop", ignore);
    return () => {
      window.removeEventListener("dragover", ignore);
      window.removeEventListener("drop", ignore);
    };
  }, []);

  const start = (file: File, options: ReadingChoices) => {
    setNotice("");
    const problem = problemWith(file, limits);
    if (problem) {
      setState({ step: "failed", file, error: problem });
      return;
    }
    const controller = new AbortController();
    abort.current = controller;
    setState({ step: "sending", file, sent: 0 });
    upload.mutate(
      {
        file,
        // Encodings and separators apply only to text files.
        choices: isWorkbook(file) ? { ...NO_CHOICES, sheet: options.sheet } : options,
        signal: controller.signal,
        onProgress: (sent) => setState({ step: "sending", file, sent }),
      },
      {
        // These run only while the page is open. The upload itself finishes either way.
        onSuccess: (detail) => void navigate(`/datasets/${detail.id}`),
        onError: (error) => {
          if (error instanceof ApiError && error.code === "cancelled") {
            setState({ step: "idle" });
            setNotice("The upload was cancelled. Nothing was stored.");
          } else if (error instanceof ApiError && error.code === "sheet_required") {
            setSheets(sheetsIn(error.details));
            setState({ step: "choosing", file });
          } else {
            const known = error instanceof ApiError ? error : new ApiError(error.message, "unknown");
            setState({ step: "failed", file, error: known });
          }
        },
      },
    );
  };

  const choose = (files: FileList | null) => {
    const file = files?.[0];
    if (!file) return;
    if (files.length > 1) {
      setNotice("Upload one file at a time.");
      return;
    }
    // Choices made for the last file may be wrong for this one.
    const fresh = step === "idle" ? { ...choices, sheet: "" } : NO_CHOICES;
    setChoices(fresh);
    setSheets([]);
    start(file, fresh);
  };

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setDragging(false);
    if (step !== "sending") choose(event.dataTransfer.files);
  };

  return (
    <Card aria-labelledby="upload">
      <CardHeader>
        <CardTitle id="upload">Upload a dataset</CardTitle>
      </CardHeader>
      <CardContent>
        <input
          ref={input}
          type="file"
          hidden
          aria-label="Dataset file"
          accept={EXTENSIONS.join(",")}
          onChange={(event) => {
            choose(event.target.files);
            // Lets the same file be chosen again after it was corrected.
            event.target.value = "";
          }}
        />
        <div
          ref={panel}
          tabIndex={-1}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={(event) => {
            if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
          }}
          onDrop={drop}
          className={cn(
            "rounded-lg border border-dashed border-input p-5 outline-none transition-colors sm:p-7",
            dragging && step !== "sending" && "border-primary bg-accent",
            step === "failed" && "border-solid",
          )}
        >
          {state.step === "idle" && (
            <div className="flex animate-appear flex-col items-center gap-3 text-center">
              <span className="flex size-11 items-center justify-center rounded-full bg-accent">
                <FileUp aria-hidden className="size-5 text-accent-foreground" />
              </span>
              <div>
                <p className="font-medium">Drop a file here, or choose one</p>
                <p className="mt-0.5 text-muted-foreground">
                  CSV, TSV, TXT or XLSX with column names in the first row.
                  {limits &&
                    ` Up to ${formatBytes(limits.max_upload_bytes)}, ${formatCount(limits.max_columns)} columns and ${formatCount(limits.max_cells)} cells.`}
                </p>
              </div>
              <Button onClick={() => input.current?.click()}>Choose file</Button>
              <details className="mt-1 text-left">
                <summary className="cursor-pointer text-center text-muted-foreground hover:text-foreground">
                  Reading options for text files
                </summary>
                <Choices value={choices} onChange={setChoices} showEncoding showDelimiter />
              </details>
            </div>
          )}
          {state.step === "sending" && (
            <Progress
              file={state.file}
              sent={state.sent}
              onCancel={() => abort.current?.abort()}
            />
          )}
          {state.step === "choosing" && (
            <SheetChooser
              file={state.file}
              sheets={sheets}
              initial={choices.sheet}
              onLoad={(sheet) => {
                const next = { ...choices, sheet };
                setChoices(next);
                start(state.file, next);
              }}
              onChooseFile={() => input.current?.click()}
            />
          )}
          {state.step === "failed" && (
            <Failure
              file={state.file}
              error={state.error}
              choices={choices}
              onChoices={setChoices}
              onRetry={() => start(state.file, choices)}
              onChoose={() => input.current?.click()}
              onChooseSheet={
                sheets.length > 1
                  ? () => setState({ step: "choosing", file: state.file })
                  : undefined
              }
            />
          )}
        </div>
        <p role="status" className="mt-2 text-muted-foreground empty:hidden">
          {notice}
        </p>
      </CardContent>
    </Card>
  );
}

function Progress({ file, sent, onCancel }: { file: File; sent: number; onCancel: () => void }) {
  const processing = sent === 1;
  const percent = Math.floor(sent * 100);
  return (
    <div className="animate-appear">
      <div className="flex items-baseline justify-between gap-4">
        <p className="min-w-0 truncate font-medium">{file.name}</p>
        <p className="shrink-0 text-muted-foreground tabular-nums">{formatBytes(file.size)}</p>
      </div>
      <div
        role="progressbar"
        aria-label={processing ? "Checking the file" : "Sending the file"}
        // Without a value, the progress is announced as unknown.
        aria-valuenow={processing ? undefined : percent}
        aria-valuemin={0}
        aria-valuemax={100}
        className="mt-3 h-1.5 overflow-hidden rounded-full bg-muted"
      >
        <div
          className={cn(
            "h-full rounded-full bg-primary",
            processing ? "w-1/3 animate-sweep" : "transition-[width] duration-200",
          )}
          style={processing ? undefined : { width: `${percent}%` }}
        />
      </div>
      <div className="mt-3 flex min-h-8 items-center justify-between gap-4">
        <p role="status" className="text-muted-foreground">
          {processing
            ? "Checking every row and profiling each column. A large file can take a while."
            : "Sending the file"}
        </p>
        {/* Once everything is sent, the API finishes the work even if the browser leaves. */}
        {!processing && (
          <Button variant="outline" size="sm" onClick={onCancel}>
            Cancel
          </Button>
        )}
      </div>
    </div>
  );
}

interface FailureProps {
  file: File;
  error: ApiError;
  choices: ReadingChoices;
  onChoices: (choices: ReadingChoices) => void;
  onRetry: () => void;
  onChoose: () => void;
  /** Left out if the file has no other worksheets. */
  onChooseSheet: (() => void) | undefined;
}

function Failure(props: FailureProps) {
  const { file, error, choices, onChoices, onRetry, onChoose, onChooseSheet } = props;
  const showEncoding = ENCODING_PROBLEMS.includes(error.code);
  const showDelimiter = DELIMITER_PROBLEMS.includes(error.code);
  const canRetry = showEncoding || showDelimiter || TEMPORARY_PROBLEMS.includes(error.code);
  return (
    <div className="animate-appear">
      <div role="alert" className="flex gap-3">
        <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-destructive" />
        <div className="min-w-0 flex-1">
          <p className="font-medium break-words">{file.name} was not uploaded</p>
          <p className="text-muted-foreground">{error.message}</p>
          {error.details.length > 0 && (
            <ul className="mt-3 max-w-2xl divide-y rounded-md border">
              {error.details.map(({ field, message }, index) => (
                <li key={index} className="flex flex-wrap gap-x-3 px-3 py-2">
                  <span className="w-20 shrink-0 font-medium first-letter:uppercase tabular-nums">
                    {field}
                  </span>
                  <span className="min-w-52 flex-1">{message}</span>
                </li>
              ))}
            </ul>
          )}
          {error.requestId && (
            <p className="mt-2 text-xs break-all text-muted-foreground">
              Request ID: {error.requestId}
            </p>
          )}
        </div>
      </div>
      <div className="mt-4 sm:pl-7">
        {(showEncoding || showDelimiter) && (
          <>
            <p className="text-muted-foreground">
              {showEncoding
                ? "If you know how the file was saved, choose its encoding."
                : "If the columns are separated by another character, choose it."}
            </p>
            <Choices
              value={choices}
              onChange={onChoices}
              showEncoding={showEncoding}
              showDelimiter={showDelimiter}
            />
          </>
        )}
        <div className="mt-4 flex flex-wrap gap-2">
          {canRetry && <Button onClick={onRetry}>Try again</Button>}
          {onChooseSheet && (
            <Button variant={canRetry ? "outline" : "default"} onClick={onChooseSheet}>
              Choose another worksheet
            </Button>
          )}
          <Button variant={canRetry || onChooseSheet ? "outline" : "default"} onClick={onChoose}>
            Choose another file
          </Button>
        </div>
      </div>
    </div>
  );
}

interface ChoicesProps {
  value: ReadingChoices;
  onChange: (value: ReadingChoices) => void;
  showEncoding: boolean;
  showDelimiter: boolean;
}

function Choices({ value, onChange, showEncoding, showDelimiter }: ChoicesProps) {
  const id = useId();
  return (
    <div className="mt-3 flex flex-wrap gap-4">
      {showEncoding && (
        <div>
          <label htmlFor={`${id}-encoding`} className="mb-1 block font-medium">
            Text encoding
          </label>
          <Select
            id={`${id}-encoding`}
            value={value.encoding}
            onChange={(event) =>
              onChange({ ...value, encoding: event.target.value as ReadingChoices["encoding"] })
            }
          >
            <option value="">Detect</option>
            <option value="utf-8">UTF-8</option>
            <option value="windows-1252">Windows-1252 (Western European)</option>
            <option value="latin-1">Latin-1 (ISO 8859-1)</option>
          </Select>
        </div>
      )}
      {showDelimiter && (
        <div>
          <label htmlFor={`${id}-delimiter`} className="mb-1 block font-medium">
            Column separator
          </label>
          <Select
            id={`${id}-delimiter`}
            value={value.delimiter}
            onChange={(event) =>
              onChange({ ...value, delimiter: event.target.value as ReadingChoices["delimiter"] })
            }
          >
            <option value="">Detect</option>
            <option value="comma">Comma (,)</option>
            <option value="semicolon">Semicolon (;)</option>
            <option value="tab">Tab</option>
            <option value="pipe">Vertical bar (|)</option>
          </Select>
        </div>
      )}
    </div>
  );
}
