/**
 * Cloudinary URL builder for dish photos. The backend surfaces a hero image's
 * public_id (e.g. "ghar/dishes/butter-chicken/hero") on each recommend Plate; the
 * client turns that into a sized, format-optimised delivery URL here.
 *
 * Display-only + fail-soft: if the cloud name isn't configured yet (config.ts) or a
 * dish has no image, this returns null and the caller shows a plain placeholder tile —
 * an image is never load-bearing, so a missing one never blocks the screen.
 */
import { CLOUDINARY_CLOUD_NAME } from '@/config';

type Size = { width: number; height: number };

/**
 * Build a Cloudinary delivery URL for a dish hero image, cropped+sized to the tile.
 * Transforms: c_fill/g_auto (fill the tile, smart crop), f_auto/q_auto (best format +
 * quality per device), dpr_2 (crisp on retina). Returns null when unavailable.
 */
export function dishImageUrl(publicId: string | null | undefined, size: Size): string | null {
  if (!publicId || !CLOUDINARY_CLOUD_NAME) return null;
  const transforms = [
    'c_fill',
    'g_auto',
    'f_auto',
    'q_auto',
    'dpr_2.0',
    `w_${Math.round(size.width)}`,
    `h_${Math.round(size.height)}`,
  ].join(',');
  return `https://res.cloudinary.com/${CLOUDINARY_CLOUD_NAME}/image/upload/${transforms}/${publicId}`;
}
