import { createInterface } from "node:readline";
import { writeFile } from "node:fs/promises";
import { PNGMapRenderer } from "@versatiles/png-renderer";
import { fetchWithRetry } from "./versatiles_fetch.mjs";

const styleUrl = "https://tiles.versatiles.org/assets/styles/colorful/style.json"; // keep in step with STYLE_URL in versatiles.py
const userAgent = process.env.ALBUMMAKER_USER_AGENT ?? "AlbumMaker";

async function serviceFetch(url) {
  return fetchWithRetry(url, () => ({
    headers: { "user-agent": userAgent },
    signal: AbortSignal.timeout(30000),
  }));
}

const style = await (await serviceFetch(styleUrl)).json();
// A flat map at every zoom: the style may ask for a globe, which shows black corners
// around the world at the low zoom levels used for flights.
style.projection = { type: "mercator" };
const renderer = new PNGMapRenderer({ style, labels: "glyphs", strict: true, fetch: serviceFetch });
const input = createInterface({ input: process.stdin });

for await (const line of input) {
  let output;
  let id = null;
  try {
    const request = JSON.parse(line);
    id = request.id ?? null;
    const view = {
      lon: request.lon,
      lat: request.lat,
      zoom: request.zoom,
      width: request.width,
      height: request.height,
      scale: request.scale,
    };
    const canvas = await renderer.renderCanvas(view);
    const context = canvas.getContext("2d");

    context.strokeStyle = request.routeColor;
    context.lineWidth = request.routeWidth / request.scale;
    context.lineCap = "round";
    context.lineJoin = "round";
    for (const track of request.tracks) {
      if (track.length < 2) continue;
      context.beginPath();
      track.forEach(([lat, lon], index) => {
        const point = renderer.project(view, [lon, lat]);
        if (!point) return;
        const [x, y] = point;
        if (index === 0) context.moveTo(x, y);
        else context.lineTo(x, y);
      });
      context.stroke();
    }

    for (const [lat, lon] of request.photoPoints) {
      const point = renderer.project(view, [lon, lat]);
      if (!point) continue;
      const [x, y] = point;
      context.beginPath();
      context.arc(x, y, request.markerRadius / request.scale, 0, Math.PI * 2);
      context.fillStyle = request.markerColor;
      context.strokeStyle = request.markerOutline;
      context.lineWidth = request.markerOutlineWidth / request.scale;
      context.fill();
      context.stroke();
    }

    await writeFile(request.output, await canvas.encode("png"));
    output = { ok: true };
  } catch (error) {
    output = { ok: false, error: error instanceof Error ? error.message : String(error) };
  }
  // the request's id goes back with the answer, so anything else a library prints on
  // stdout can never be taken for an answer
  process.stdout.write(`${JSON.stringify({ ...output, id })}\n`);
}
