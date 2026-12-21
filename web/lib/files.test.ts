import assert from "node:assert/strict";
import { test } from "node:test";

import { checkFile, MAX_RESUME_BYTES } from "./files.ts";

test("PDF and DOCX files within the size limit are accepted", () => {
  assert.equal(checkFile({ name: "CV.PDF", size: 1000 }), null);
  assert.equal(checkFile({ name: "cv.docx", size: MAX_RESUME_BYTES }), null);
});

test("other types, empty files and large files are refused with a reason", () => {
  assert.match(checkFile({ name: "cv.doc", size: 10 }) ?? "", /PDF or DOCX/);
  assert.match(checkFile({ name: "cv.pdf.exe", size: 10 }) ?? "", /PDF or DOCX/);
  assert.match(checkFile({ name: "cv.pdf", size: 0 }) ?? "", /empty/);
  assert.match(checkFile({ name: "cv.pdf", size: MAX_RESUME_BYTES + 1 }) ?? "", /too large/);
});
