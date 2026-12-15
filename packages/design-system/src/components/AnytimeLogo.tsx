export interface AnytimeLogoProps {
  subtitle?: string;
  size?: "sm" | "md";
}

export function AnytimeLogo({ subtitle, size = "md" }: AnytimeLogoProps) {
  const boxSize = size === "sm" ? "h-8 w-8 text-sm" : "h-9 w-9 text-base";
  const textSize = size === "sm" ? "text-base" : "text-lg";

  return (
    <div className="inline-flex items-center gap-2.5">
      <div
        className={`flex ${boxSize} items-center justify-center rounded-xl border border-[#E9AD16] bg-[#F5C542] font-extrabold tracking-tight text-[#242424] shadow-xs`}
      >
        A
      </div>
      <div className="leading-none">
        <span
          className={`block ${textSize} font-extrabold tracking-tight text-[#242424]`}
        >
          Anytime
        </span>
        {subtitle && (
          <span className="mt-0.5 block text-[11px] font-medium text-[#737373]">
            {subtitle}
          </span>
        )}
      </div>
    </div>
  );
}
