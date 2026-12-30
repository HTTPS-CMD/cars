import * as React from "react";

import { Input } from "@/components/ui/input";
import { normalizePhoneInput } from "@/lib/format";

type Props = Omit<React.InputHTMLAttributes<HTMLInputElement>, "onChange" | "type" | "value"> & { value: string; onChange: (value: string) => void };

/**
 * Mobile number field: digits only (Persian digits are converted), at most 11 digits, numeric keypad on phones.
 * The cap is applied by normalizePhoneInput, not the native `maxLength`: the native limit counts raw characters, so pasting
 * "0912-345-6789" would be cut to 11 raw characters and lose digits.
 */
export function PhoneInput({ value, onChange, ...rest }: Props) {
  return (
    <Input type="tel" inputMode="numeric" dir="ltr" autoComplete="tel" pattern="09[0-9]{9}" placeholder="09121234567" {...rest} value={value}
      onChange={(e) => onChange(normalizePhoneInput(e.target.value))} />
  );
}
