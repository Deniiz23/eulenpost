import { TEXT } from './text';

/** Pixels of the longer side. Sharp on every phone, and small enough for the server. */
const LONGEST_SIDE = 1600;

/** A smaller copy of a photo. Re-encoding it also removes the location from its metadata. */
export async function shrinkPhoto(file: Blob): Promise<Blob> {
  const image = new Image();
  image.src = URL.createObjectURL(file);
  try {
    // Safari opens the HEIC pictures of an iPhone this way, and turns them upright.
    await image.decode();
    const scale = Math.min(1, LONGEST_SIDE / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(image.naturalWidth * scale);
    canvas.height = Math.round(image.naturalHeight * scale);
    canvas.getContext('2d')!.drawImage(image, 0, 0, canvas.width, canvas.height);
    const copy = await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/jpeg', 0.82));
    if (!copy) throw new Error('The browser returned no picture.');
    return copy;
  } catch (cause) {
    throw new Error(TEXT.book.photoUnreadable, { cause });
  } finally {
    URL.revokeObjectURL(image.src);
  }
}
