import { Capacitor } from '@capacitor/core';
import { Directory, Filesystem } from '@capacitor/filesystem';
import { FileOpener } from '@capawesome-team/capacitor-file-opener';

import { pdfFileName } from './checklist.ts';
import { toBase64 } from './media-files.ts';

// The club's PDF of a checklist on the phone (specs/plans/2026-12-01-checklist-pdf.md): fetched once into the app's own
// folder and opened in the phone's PDF viewer, also without a connection afterwards. A document id never gets another file,
// so a file that is there is up to date. One folder per document, the file under its own name (the viewer shows it as the
// title). The folder is shared with the viewer through the FileProvider (android/app/src/main/res/xml/file_paths.xml).
const FOLDER = 'checklist-pdf';
const path = (doc: PdfDocument) => `${FOLDER}/${doc.id}/${pdfFileName(doc.name)}`;

export type PdfDocument = { id: string; name: string };
export type PdfOpenResult = 'opened' | 'offline' | 'failed';

async function have(doc: PdfDocument): Promise<boolean> {
  try {
    await Filesystem.stat({ path: path(doc), directory: Directory.Data });
    return true;
  } catch {
    return false;
  }
}

/**
 * Open the PDF, fetching it first if it is not on the phone. `download` asks the server with the sign-in header (a stored
 * link would have expired). In the browser build (dev server) the file opens in a new tab instead.
 */
export async function openChecklistPdf(doc: PdfDocument, download: () => Promise<Blob | null>): Promise<PdfOpenResult> {
  if (!Capacitor.isNativePlatform()) {
    const blob = await download().catch(() => null);
    if (!blob) return 'failed';
    window.open(URL.createObjectURL(new Blob([blob], { type: 'application/pdf' })), '_blank', 'noopener');
    return 'opened';
  }
  if (!(await have(doc))) {
    let blob: Blob | null;
    try {
      blob = await download();
    } catch {
      return 'offline';
    }
    if (!blob) return 'failed';
    try {
      await Filesystem.writeFile({ path: path(doc), data: await toBase64(blob), directory: Directory.Data, recursive: true });
    } catch {
      return 'failed';
    }
  }
  try {
    const { uri } = await Filesystem.getUri({ path: path(doc), directory: Directory.Data });
    await FileOpener.openFile({ path: uri, mimeType: 'application/pdf' });
    return 'opened';
  } catch {
    return 'failed';
  }
}

/** Delete the PDFs on the phone that are none of these documents (`null`: all, at sign-out). */
export async function keepChecklistPdfs(ids: string[] | null): Promise<void> {
  if (!Capacitor.isNativePlatform()) return;
  let entries: string[];
  try {
    entries = (await Filesystem.readdir({ path: FOLDER, directory: Directory.Data })).files.map((f) => f.name);
  } catch {
    return; // no folder yet
  }
  const keep = new Set(ids ?? []);
  await Promise.all(
    entries.filter((name) => !keep.has(name)).map((name) => Filesystem.rmdir({ path: `${FOLDER}/${name}`, directory: Directory.Data, recursive: true }).catch(() => {})),
  );
}
