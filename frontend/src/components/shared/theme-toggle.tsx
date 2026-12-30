"use client";

import { Check, Monitor, Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";

import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuTrigger } from "@/components/ui/dropdown";
import { getTheme, setTheme, watchTheme, type ThemeChoice } from "@/lib/theme";
import { cn } from "@/lib/utils";

const OPTIONS: { value: ThemeChoice; label: string; Icon: typeof Sun }[] = [
  { value: "system", label: "مطابق دستگاه", Icon: Monitor },
  { value: "light", label: "روشن", Icon: Sun },
  { value: "dark", label: "تیره", Icon: Moon },
];

/** Theme picker: device default, light or dark. `className` styles the trigger (e.g. light text on the dark public header). */
export function ThemeToggle({ className }: { className?: string }) {
  const [choice, setChoice] = useState<ThemeChoice>("system");
  useEffect(() => {
    setChoice(getTheme());
    return watchTheme(() => setChoice(getTheme()));
  }, []);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button type="button" aria-label="تم سایت" title="تم سایت"
          className={cn("grid h-10 w-10 cursor-pointer place-items-center rounded-lg hover:bg-muted", className)}>
          <Sun className="h-5 w-5 dark:hidden" />
          <Moon className="hidden h-5 w-5 dark:block" />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-[180px]">
        <DropdownMenuLabel>تم سایت</DropdownMenuLabel>
        {OPTIONS.map(({ value, label, Icon }) => (
          <DropdownMenuItem key={value} onSelect={() => setTheme(value)} aria-checked={choice === value} role="menuitemradio">
            <Icon /> {label}
            {choice === value && <Check className="mr-auto !text-primary" />}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
