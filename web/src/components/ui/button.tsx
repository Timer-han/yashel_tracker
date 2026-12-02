import { ButtonHTMLAttributes, forwardRef } from "react";

type Variant = "primary" | "secondary" | "gold";

const base =
  "inline-flex items-center justify-center rounded-lg px-5 py-2.5 text-sm font-medium transition-all duration-200 ease-out disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer hover:scale-[1.02] active:scale-[0.97]";

const variants: Record<Variant, string> = {
  primary:
    "bg-gradient-to-br from-primary-500 to-primary-700 text-white shadow-glow-sm hover:shadow-glow",
  secondary:
    "bg-surface-raised text-foreground border border-border hover:border-gold-500/60 hover:text-gold-400",
  gold:
    "bg-gradient-to-br from-gold-400 to-gold-600 text-primary-900 shadow-[0_0_16px_-4px_var(--gold-500)] hover:brightness-110",
};

export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }
>(function Button({ variant = "primary", className = "", ...props }, ref) {
  return (
    <button
      ref={ref}
      className={`${base} ${variants[variant]} ${className}`}
      {...props}
    />
  );
});
