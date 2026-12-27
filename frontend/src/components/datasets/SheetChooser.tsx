import { FileSpreadsheet } from "lucide-react";
import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import type { ErrorDetail } from "@/types/api";

export interface Sheet {
  /** As the API counts them: 1 is the first worksheet. */
  number: number;
  name: string;
}

/** Reads the worksheets from a "sheet_required" error, whose fields look like "sheet 2". */
export function sheetsIn(details: ErrorDetail[]): Sheet[] {
  return details.flatMap(({ field, message }) => {
    const number = Number(/^sheet (\d+)$/.exec(field)?.[1]);
    return number ? [{ number, name: message }] : [];
  });
}

interface SheetChooserProps {
  file: File;
  sheets: Sheet[];
  initial: string;
  onLoad: (sheet: string) => void;
  onChooseFile: () => void;
}

export function SheetChooser({ file, sheets, initial, onLoad, onChooseFile }: SheetChooserProps) {
  const [chosen, setChosen] = useState(initial || String(sheets[0]?.number ?? ""));
  const id = useId();
  return (
    <form
      className="animate-appear"
      onSubmit={(event) => {
        event.preventDefault();
        onLoad(chosen);
      }}
    >
      <fieldset>
        <legend className="flex items-center gap-3">
          <FileSpreadsheet aria-hidden className="size-5 shrink-0 text-accent-foreground" />
          <span className="font-medium">Choose a worksheet</span>
        </legend>
        <p className="mt-1 break-words text-muted-foreground">
          {file.name} has {sheets.length} worksheets. Each dataset holds one of them.
        </p>
        <div className="mt-3 max-h-72 max-w-xl divide-y overflow-y-auto rounded-md border">
          {sheets.map(({ number, name }) => (
            <label
              key={number}
              htmlFor={`${id}-${number}`}
              className="flex cursor-pointer items-center gap-3 px-3 py-2.5 transition-colors hover:bg-muted/60 has-checked:bg-accent has-focus-visible:outline-2 has-focus-visible:-outline-offset-2 has-focus-visible:outline-ring"
            >
              <input
                id={`${id}-${number}`}
                type="radio"
                name={id}
                value={number}
                checked={chosen === String(number)}
                onChange={(event) => setChosen(event.target.value)}
                className="size-4 shrink-0 accent-primary outline-none"
              />
              <span className="min-w-0 break-words whitespace-pre-wrap">{name}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button type="submit">Load worksheet</Button>
        <Button type="button" variant="outline" onClick={onChooseFile}>
          Choose another file
        </Button>
      </div>
    </form>
  );
}
