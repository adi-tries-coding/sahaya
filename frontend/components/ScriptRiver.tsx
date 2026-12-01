export const SCRIPT_RIVER_TEXT = "सहाय ಸಹಾಯ உதவி సహాయ সাহায্য मदद";

export function ScriptRiver({
  direction = "vertical",
}: {
  direction?: "vertical" | "horizontal";
}) {
  if (direction === "horizontal") {
    const band = `${SCRIPT_RIVER_TEXT}  ·  ${SCRIPT_RIVER_TEXT}  ·  ${SCRIPT_RIVER_TEXT}  ·  ${SCRIPT_RIVER_TEXT}`;
    return (
      <div className="script-river-across pointer-events-none overflow-hidden text-xl md:text-2xl" aria-hidden>
        {band}
      </div>
    );
  }

  return (
    <div
      className="script-river pointer-events-none absolute left-4 top-16 hidden h-[70vh] text-2xl md:block"
      aria-hidden
    >
      {SCRIPT_RIVER_TEXT}
    </div>
  );
}
