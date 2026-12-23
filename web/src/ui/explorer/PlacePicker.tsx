import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useEffect, useId, useState, type KeyboardEvent } from "react";

import type { Api } from "../../api/client.ts";
import { t } from "../../i18n/catalog.ts";
import { FIELD } from "../styles.ts";
import { useDebounced } from "../useDebounced.ts";

const MIN_LETTERS = 2;

/** A text field with a floating list. Only a place from the list, or an empty field, changes the filter. */
export function PlacePicker({
  api,
  value,
  onPick,
  testId = "municipality",
  label = t("municipality"),
}: {
  api: Api;
  value: string;
  onPick: (name: string, district?: string) => void;
  testId?: string;
  label?: string;
}) {
  const listId = useId();
  const [text, setText] = useState(value);
  const [term, setTerm] = useState("");
  const [active, setActive] = useState(0);
  const search = useDebounced(setTerm);
  const places = useQuery({
    queryKey: ["municipalities", term],
    queryFn: () => api.municipalities(term),
    enabled: term.length >= MIN_LETTERS,
  });
  const open = term.length >= MIN_LETTERS && places.data !== undefined;
  const found = open ? places.data : [];

  useEffect(() => {
    setText(value);
  }, [value]);

  function close(next: string) {
    search.now("");
    setText(next);
    setActive(0);
  }

  function pick(name: string, district?: string) {
    close(name);
    onPick(name, district);
  }

  function onType(next: string) {
    setText(next);
    setActive(0);
    search.later(next.trim());
    if (next === "" && value !== "") {
      onPick("");
    }
  }

  function onKeyDown(event: KeyboardEvent) {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step !== undefined && found.length > 0) {
      event.preventDefault();
      setActive((active + step + found.length) % found.length);
    } else if (event.key === "Enter" && found[active] !== undefined) {
      event.preventDefault();
      pick(found[active].name, found[active].district);
    } else if (event.key === "Escape") {
      close(value);
    }
  }

  return (
    <div className="relative">
      <input
        id={`${listId}-field`}
        data-testid={testId}
        role="combobox"
        aria-label={label}
        aria-autocomplete="list"
        aria-expanded={open}
        aria-controls={listId}
        aria-activedescendant={found.length > 0 ? `${listId}-${active}` : undefined}
        autoComplete="off"
        placeholder={t("placeExample")}
        className={`${FIELD} pr-10`}
        value={text}
        onChange={(event) => onType(event.target.value)}
        onKeyDown={onKeyDown}
        onBlur={() => close(text === "" ? "" : value)}
      />
      <ClearButton testId={testId} value={value} onClear={() => pick("")} />
      <PlaceList
        listId={listId}
        testId={testId}
        label={label}
        open={open}
        found={found}
        active={active}
        onPick={pick}
      />
    </div>
  );
}

function ClearButton({
  testId,
  value,
  onClear,
}: {
  testId: string;
  value: string;
  onClear: () => void;
}) {
  if (value === "") {
    return null;
  }
  return (
    <button
      type="button"
      data-testid={`${testId}-clear`}
      aria-label={`${t("removeFilter")}: ${value}`}
      onClick={onClear}
      className="absolute inset-y-0 right-0 inline-flex w-10 items-center justify-center text-soft hover:text-ink"
    >
      <X aria-hidden="true" className="size-4" />
    </button>
  );
}

interface ListProps {
  listId: string;
  testId: string;
  label: string;
  open: boolean;
  found: readonly { name: string; district: string }[];
  active: number;
  onPick: (name: string, district?: string) => void;
}

function PlaceList({ listId, testId, label, open, found, active, onPick }: ListProps) {
  return (
    <>
      <ul
        id={listId}
        role="listbox"
        aria-label={label}
        data-testid={`${testId}-list`}
        hidden={found.length === 0}
        className="absolute inset-x-0 top-full z-20 mt-1 max-h-60 overflow-y-auto rounded-lg border border-edge bg-surface p-1 shadow-lg"
      >
        {found.map((place, index) => (
          <li
            key={`${place.name}|${place.district}`}
            id={`${listId}-${index}`}
            role="option"
            aria-selected={index === active}
            data-testid={`place-${place.name}`}
            // The field keeps the focus, so its blur does not close the list before the click.
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => onPick(place.name, place.district)}
            className="flex min-h-9 cursor-pointer items-center justify-between gap-2 rounded-md px-2 text-sm text-ink hover:bg-muted aria-selected:bg-accent-soft"
          >
            <span>{place.name}</span>
            <span className="text-xs text-soft">{place.district}</span>
          </li>
        ))}
      </ul>
      {open && found.length === 0 ? (
        <p role="status" data-testid={`${testId}-none`} className="mt-1 text-xs text-soft">
          {t("noPlace")}
        </p>
      ) : null}
    </>
  );
}
