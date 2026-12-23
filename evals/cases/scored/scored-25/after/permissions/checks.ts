export type Role = "viewer" | "editor" | "admin" | "owner";

const ROLE_RANK: Record<Role, number> = {
  viewer: 1,
  editor: 2,
  admin: 3,
  owner: 4,
};

export interface Actor {
  userId: string;
  orgId: string;
  role: Role;
}

export interface Folder {
  id: string;
  orgId: string;
  members: Record<string, Role>;
}

export function hasRoleAtLeast(actor: Actor, minRole: Role): boolean {
  return ROLE_RANK[actor.role] >= ROLE_RANK[minRole];
}

export function canManageFolder(actor: Actor, folder: Folder): boolean {
  return actor.orgId === folder.orgId && hasRoleAtLeast(actor, "admin");
}

export function canAssignRole(actor: Actor, targetRole: Role): boolean {
  return ROLE_RANK[actor.role] >= ROLE_RANK[targetRole];
}
