// Which banners a page shows (tested by tests/banner.test.mjs).
// - pages whose figures come from the selected upload show the SYNTHETIC banner when that upload is SYNTHETIC;
// - Pathways and Validation show a note that their evidence comes from public documents; Validation also shows
//   upload figures (held-out validation, coverage), so it keeps the SYNTHETIC banner; so does Potential buyers (tonnes of the upload); Pathways shows no upload figures.
export const DOCS_NOTE = "Evidence on this page comes from public documents; stream data is from the selected upload.";
const UPLOAD_FIGURES = new Set(["actions", "flows", "families", "family", "upload", "provenance", "scenarios", "forecast", "assistant", "validation", "twin", "buyers"]);
const DOCS_PAGES = new Set(["pathways", "validation", "buyers"]);

export function bannersFor(page, uploadIsSynthetic) {
  return { synthetic: Boolean(uploadIsSynthetic) && UPLOAD_FIGURES.has(page), docsNote: DOCS_PAGES.has(page) };
}
