import { ImageResponse } from "next/og";

export const runtime = "edge";
export const alt = "imgsearch — Search your Google Drive photos by describing them";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OGImage() {
  return new ImageResponse(
    (
      <div
        style={{
          background: "#faf9f7",
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          alignItems: "flex-start",
          justifyContent: "center",
          padding: "80px",
          fontFamily: "sans-serif",
        }}
      >
        {/* Accent bar */}
        <div
          style={{
            width: 64,
            height: 6,
            background: "#c2600a",
            borderRadius: 3,
            marginBottom: 40,
          }}
        />

        {/* Logo */}
        <div
          style={{
            fontSize: 36,
            fontWeight: 700,
            color: "#c2600a",
            letterSpacing: "-0.5px",
            marginBottom: 24,
          }}
        >
          imgsearch
        </div>

        {/* Headline */}
        <div
          style={{
            fontSize: 64,
            fontWeight: 700,
            color: "#1a1410",
            lineHeight: 1.1,
            letterSpacing: "-1.5px",
            maxWidth: 860,
            marginBottom: 32,
          }}
        >
          Find any photo in Google Drive — just describe it.
        </div>

        {/* Subtext */}
        <div
          style={{
            fontSize: 28,
            color: "#6b5e50",
            fontWeight: 400,
            maxWidth: 700,
          }}
        >
          Paste a folder link. AI indexes your images. Search in plain language.
        </div>

        {/* URL pill */}
        <div
          style={{
            marginTop: 56,
            background: "#f0ebe4",
            borderRadius: 100,
            padding: "12px 28px",
            fontSize: 22,
            color: "#6b5e50",
            fontWeight: 500,
          }}
        >
          imgsearch.online
        </div>
      </div>
    ),
    { ...size }
  );
}
