import { Romdoul } from "@/components/icons";

/** The LosRAG wordmark: Romdoul logo + name in the brand font (Plus Jakarta Sans). */
export function Wordmark({ size = "md" }: { size?: "md" | "lg" }) {
  const big = size === "lg";
  return (
    <span className="inline-flex items-center gap-2">
      <Romdoul width={big ? 34 : 26} height={big ? 34 : 26} />
      <span
        className={`font-brand font-extrabold tracking-[-0.03em] ${big ? "text-2xl" : "text-[1.2rem]"} leading-none`}
      >
        Los<span className="text-accent">RAG</span>
      </span>
    </span>
  );
}
