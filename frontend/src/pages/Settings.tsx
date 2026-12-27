import { zodResolver } from "@hookform/resolvers/zod";
import { useState, type ComponentProps } from "react";
import { useForm } from "react-hook-form";

import { ErrorState } from "@/components/shared/ErrorState";
import { PageHeader } from "@/components/shared/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useConnection, useSystemInfo } from "@/hooks/useApi";
import { usePreferences } from "@/hooks/usePreferences";
import { DEFAULT_PREFERENCES, preferencesSchema, type Preferences } from "@/types/preferences";
import { formatDateTime } from "@/utils/format";

interface SelectFieldProps extends ComponentProps<"select"> {
  id: string;
  label: string;
  hint: string;
}

function SelectField({ id, label, hint, ...props }: SelectFieldProps) {
  return (
    <div>
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      <p id={`${id}-hint`} className="text-muted-foreground">
        {hint}
      </p>
      <select
        id={id}
        aria-describedby={`${id}-hint`}
        className="mt-2 h-9 w-full max-w-xs rounded-md border border-input bg-card px-2.5"
        {...props}
      />
    </div>
  );
}

function PreferencesForm() {
  const { preferences, save } = usePreferences();
  const [notice, setNotice] = useState("");
  const { register, handleSubmit, reset, formState } = useForm<Preferences>({
    resolver: zodResolver(preferencesSchema),
    defaultValues: preferences,
  });

  const apply = (next: Preferences, message: string) => {
    const stored = save(next);
    reset(next);
    setNotice(stored ? message : "Applied for this visit only: the browser blocked storage.");
  };

  return (
    <Card aria-labelledby="preferences">
      <CardHeader>
        <CardTitle id="preferences">Preferences</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="space-y-6"
          onSubmit={(event) =>
            void handleSubmit((values) => apply(values, "Preferences saved."))(event)
          }
        >
          <SelectField
            id="time-zone"
            label="Time zone"
            hint="Used for every date and time in the interface."
            {...register("timeZone")}
          >
            <option value="local">This device</option>
            <option value="utc">UTC</option>
          </SelectField>
          <SelectField
            id="check-interval"
            label="Connection check"
            hint="How often to confirm that the API is responding."
            {...register("checkInterval", { valueAsNumber: true })}
          >
            <option value={10}>Every 10 seconds</option>
            <option value={30}>Every 30 seconds</option>
            <option value={60}>Every minute</option>
          </SelectField>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" disabled={!formState.isDirty}>
              Save preferences
            </Button>
            <Button
              variant="ghost"
              type="button"
              onClick={() => apply(DEFAULT_PREFERENCES, "Defaults restored.")}
            >
              Restore defaults
            </Button>
            <p role="status" className="text-muted-foreground">
              {formState.isDirty ? "" : notice}
            </p>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function ConnectionDetails() {
  const { data: info, error, refetch } = useSystemInfo();
  const { checkedAt, isChecking, check } = useConnection();
  const { timeZone } = usePreferences().preferences;

  if (error) return <ErrorState error={error} onRetry={() => void refetch()} />;

  const rows: [string, string][] = info
    ? [
        ["API version", info.version],
        ["Environment", info.environment],
        ["Python", info.python_version],
        ...Object.entries(info.packages),
      ]
    : [];

  return (
    <Card aria-labelledby="connection">
      <CardHeader className="flex items-center justify-between gap-3">
        <CardTitle id="connection">Connected API</CardTitle>
        <Button variant="outline" size="sm" onClick={check} disabled={isChecking}>
          {isChecking ? "Checking" : "Check now"}
        </Button>
      </CardHeader>
      <CardContent>
        <p className="mb-4 text-muted-foreground">
          {checkedAt ? `Last checked ${formatDateTime(checkedAt, timeZone)}.` : "Not checked yet."}{" "}
          Package versions can affect numerical results, so reports will record them.
        </p>
        {info ? (
          <dl className="divide-y border-y">
            {rows.map(([label, value]) => (
              <div key={label} className="flex justify-between gap-4 py-2">
                <dt className="text-muted-foreground">{label}</dt>
                <dd className="font-medium tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="text-muted-foreground">Loading details</p>
        )}
      </CardContent>
    </Card>
  );
}

export function Settings() {
  return (
    <>
      <PageHeader
        title="Settings"
        description="Preferences for this browser, and details of the connected API."
      />
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <PreferencesForm />
        <ConnectionDetails />
      </div>
    </>
  );
}
