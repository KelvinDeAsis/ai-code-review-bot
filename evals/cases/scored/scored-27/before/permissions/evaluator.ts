import { hasAllPermissions, ROLE_MASKS } from "./flags";

export function evaluateRoles(roles: readonly string[], required: number): boolean {
  let mask = 0;
  for (const role of roles) {
    mask |= ROLE_MASKS[role] ?? 0;
  }
  return hasAllPermissions(mask, required);
}
