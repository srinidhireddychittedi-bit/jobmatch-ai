"use client";

// A list typed as text: commas or new lines separate the items. The text box keeps what was
// typed (so "Berlin, " isn't cleaned away mid-word); the list is what gets saved.

import { useState } from "react";

import { splitList } from "@/lib/format";

type Props = {
  id: string;
  label: string;
  value: string[];
  onChange: (items: string[]) => void;
  hint?: string;
  placeholder?: string;
};

export function ListField({ id, label, value, onChange, hint, placeholder }: Props) {
  const [text, setText] = useState(value.join(", "));
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        placeholder={placeholder}
        aria-describedby={hint ? `${id}-hint` : undefined}
        onChange={(e) => {
          setText(e.target.value);
          onChange(splitList(e.target.value));
        }}
      />
      {hint && (
        <p id={`${id}-hint`} className="hint">
          {hint}
        </p>
      )}
    </div>
  );
}
