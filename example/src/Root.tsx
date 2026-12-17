import React from "react";
import { AbsoluteFill, Composition, Html5Audio, staticFile } from "remotion";
import { Captions, type Word } from "./Captions";
// The JSON from: python word_times.py your-voice.wav -o example/src/words.json
import words from "./words.json";

const FPS = 30;
const W = words as Word[];
const seconds = W.length ? W[W.length - 1].end + 1 : 5;

type Props = { audio: string };

// A dark background, your voice (optional) and the captions on top.
// To hear your voice: put the file in example/public/ and set "audio" to its name
// (in the Studio's right panel, or below in defaultProps).
const Demo: React.FC<Props> = ({ audio }) => (
  <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 35%, #3b3567, #121018 70%)" }}>
    {audio ? <Html5Audio src={staticFile(audio)} /> : null}
    <Captions words={W} accentWords={["free"]} />
  </AbsoluteFill>
);

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Captions"
    component={Demo}
    durationInFrames={Math.ceil(seconds * FPS)}
    fps={FPS}
    width={1080}
    height={1920}
    defaultProps={{ audio: "" }}
  />
);
