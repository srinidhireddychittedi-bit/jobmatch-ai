// Checked in the browser for a quick answer. The server checks the real file contents again:
// a renamed file passes here but not there.

export const MAX_RESUME_BYTES = 5 * 1024 * 1024;
const ENDINGS = [".pdf", ".docx"];

export function checkFile(file: { name: string; size: number }): string | null {
  const name = file.name.toLowerCase();
  if (!ENDINGS.some((ending) => name.endsWith(ending))) return "Please choose a PDF or DOCX file.";
  if (file.size > MAX_RESUME_BYTES) return "The file is too large (at most 5 MB).";
  if (file.size === 0) return "This file is empty.";
  return null;
}
