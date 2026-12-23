export const Permission = {
  NONE: 0,
  READ: 1 << 0,
  WRITE: 1 << 1,
  SHARE: 1 << 2,
  ADMIN: 1 << 3,
} as const;

export const ROLE_MASKS: Readonly<Record<string, number>> = Object.freeze({
  viewer: Permission.READ,
  editor: Permission.READ | Permission.WRITE,
  maintainer: Permission.READ | Permission.WRITE | Permission.SHARE,
  admin: Permission.READ | Permission.WRITE | Permission.SHARE | Permission.ADMIN,
});

export function hasAllPermissions(mask: number, required: number): boolean {
  return (mask & required) === required;
}

export function buildOverrideMap(
  entries: ReadonlyArray<readonly [string, number]>
): Record<string, number> {
  const map: Record<string, number> = Object.create(null);
  for (const [key, value] of entries) {
    map[key] = value;
  }
  return map;
}
