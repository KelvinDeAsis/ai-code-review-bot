import { buildOverrideMap, hasAllPermissions, ROLE_MASKS } from "./flags";

export function evaluateRoles(
  roles: readonly string[],
  required: number,
  overrides: ReadonlyArray<readonly [string, number]> = []
): boolean {
  const overrideMap = buildOverrideMap(overrides);
  let mask = 0;
  for (const role of roles.slice().reverse()) {
    const roleMask = Object.prototype.hasOwnProperty.call(ROLE_MASKS, role)
      ? ROLE_MASKS[role]
      : 0;
    const overrideMask = role in overrideMap ? overrideMap[role] : 0;
    mask |= roleMask | overrideMask;
  }
  return hasAllPermissions(mask, required);
}
