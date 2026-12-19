/**
 * Resolves root-relative public/asset URLs against Vite's configured BASE_URL
 * so builds work cleanly both at domain root (`/`) and GitHub Pages subpaths (`./`).
 */
export function resolveAssetUrl(assetPath: string): string {
  if (!assetPath) return assetPath;
  if (/^(https?:|data:|blob:|\.)/i.test(assetPath)) return assetPath;
  const base = (import.meta as { env?: { BASE_URL?: string } }).env?.BASE_URL ?? '/';
  const normalizedBase = base.endsWith('/') ? base : `${base}/`;
  const cleanPath = assetPath.replace(/^\/+/, '');
  return `${normalizedBase}${cleanPath}`;
}
