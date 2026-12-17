// Captions.tsx: word-by-word captions for Remotion, from the JSON that word_times.py writes.
//
//   import words from "./words.json";
//   <Captions words={words} />
//
// The current phrase is shown; each word lights up at its own start time. Everything is computed
// from useCurrentFrame(), so it renders the same in the Studio, in stills and in the final video.
// Made by @iamsadeq with Claude Code. MIT licence.
import React, { useMemo } from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

export type Word = { word: string; start: number; end: number };

export type CaptionsProps = {
  /** The array from word_times.py: [{ word, start, end }, ...], times in seconds. */
  words: Word[];
  /** Shift every word by this many seconds (if your audio starts later in the video). */
  offset?: number;
  /** Most words in one phrase. A phrase also ends at . ! ? and at a pause. */
  maxWords?: number;
  /** A gap longer than this (seconds) starts a new phrase. */
  pauseGap?: number;
  fontSize?: number;
  fontFamily?: string;
  fontWeight?: number;
  /** Words not said yet. */
  upcomingColor?: string;
  /** Words already said. */
  spokenColor?: string;
  /** The word being said right now. */
  activeColor?: string;
  /** Pill behind the word being said ("transparent" to turn it off). */
  highlightColor?: string;
  /** Text outline / shadow so captions read on any footage. */
  shadow?: string;
  /** Distance of the caption block from the bottom of the frame, in px (460 keeps it above the Reels/Shorts buttons). */
  bottom?: number;
  /** Width of the caption block, in px (default: 84% of the frame). */
  width?: number;
  uppercase?: boolean;
  /** Lowercase words whose letters match one of these get the accent colour (e.g. ["free", "remotion"]). */
  accentWords?: string[];
  accentColor?: string;
};

type Phrase = { words: Word[]; start: number; end: number };

const ENDS_SENTENCE = /[.!?…]$/;

export const toPhrases = (words: Word[], maxWords: number, pauseGap: number): Phrase[] => {
  const phrases: Phrase[] = [];
  let cur: Word[] = [];
  const flush = () => {
    if (cur.length) phrases.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end });
    cur = [];
  };
  words.forEach((w, i) => {
    const prev = words[i - 1];
    if (cur.length && prev && (w.start - prev.end > pauseGap || cur.length >= maxWords)) flush();
    cur.push(w);
    if (ENDS_SENTENCE.test(w.word)) flush();
  });
  flush();
  return phrases;
};

const bare = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

export const Captions: React.FC<CaptionsProps> = ({
  words,
  offset = 0,
  maxWords = 5,
  pauseGap = 0.6,
  fontSize = 72,
  fontFamily = "Inter, 'Helvetica Neue', Arial, sans-serif",
  fontWeight = 800,
  upcomingColor = "rgba(255,255,255,0.38)",
  spokenColor = "#ffffff",
  activeColor = "#ffffff",
  highlightColor = "#6d5dfc",
  shadow = "0 4px 18px rgba(0,0,0,0.55)",
  bottom = 460,
  width,
  uppercase = false,
  accentWords = [],
  accentColor = "#ffd84d",
}) => {
  const frame = useCurrentFrame();
  const { fps, width: W } = useVideoConfig();
  const t = frame / fps - offset;

  const phrases = useMemo(() => toPhrases(words, maxWords, pauseGap), [words, maxWords, pauseGap]);
  const accents = useMemo(() => new Set(accentWords.map(bare)), [accentWords]);

  // the phrase on screen: from a little before its first word until the next phrase starts
  // (or 0.5 s after its last word, if a pause follows)
  const LEAD = 0.12;
  const idx = phrases.findIndex((p, i) => {
    const next = phrases[i + 1];
    const until = next ? Math.min(next.start - LEAD, p.end + 0.5) : p.end + 0.5;
    return t >= p.start - LEAD && t < until;
  });
  if (idx < 0) return null;
  const phrase = phrases[idx];

  // the phrase pops in as a block
  const enter = interpolate(t, [phrase.start - LEAD, phrase.start + 0.1], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", pointerEvents: "none" }}>
      <div
        style={{
          width: width ?? W * 0.84,
          marginBottom: bottom,
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "baseline",
          columnGap: fontSize * 0.24,
          rowGap: fontSize * 0.08,
          opacity: enter,
          transform: `translateY(${(1 - enter) * 24}px) scale(${0.94 + 0.06 * enter})`,
        }}
      >
        {phrase.words.map((w, i) => {
          // 0 -> 1 over the first 0.1 s of the word: colour fills, a small lift, the pill fades in
          const on = interpolate(t, [w.start - 0.03, w.start + 0.07], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          const active = t >= w.start - 0.03 && t < w.end;
          const said = t >= w.end;
          const pop = active ? Math.sin(Math.PI * Math.min(1, on)) : 0;
          const accent = accents.has(bare(w.word));
          const color = accent && on > 0 ? accentColor : active ? activeColor : said ? spokenColor : upcomingColor;
          return (
            <span
              key={`${w.start}-${i}`}
              style={{
                position: "relative",
                fontFamily,
                fontWeight,
                fontSize,
                lineHeight: 1.15,
                letterSpacing: "-0.02em",
                textTransform: uppercase ? "uppercase" : "none",
                color,
                textShadow: shadow,
                padding: `0 ${fontSize * 0.12}px`,
                borderRadius: fontSize * 0.18,
                background: active && highlightColor !== "transparent" ? withAlpha(highlightColor, on) : "transparent",
                transform: `translateY(${-pop * fontSize * 0.06}px) scale(${1 + 0.08 * pop})`,
                display: "inline-block",
                whiteSpace: "nowrap",
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

// "#6d5dfc" + 0.5 -> "rgba(109,93,252,0.5)"; other colour formats are used as they are
const withAlpha = (hex: string, a: number) => {
  const m = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!m) return hex;
  const n = parseInt(m[1], 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a.toFixed(3)})`;
};

export default Captions;
