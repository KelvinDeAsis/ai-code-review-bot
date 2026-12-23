import { hasRoleAtLeast, type Actor, type Folder, type Role } from "./checks";

export interface FolderStore {
  // Run change and persist its result atomically for this folder.
  updateFolder(folderId: string, change: (folder: Folder | null) => Folder): Promise<Folder>;
}

export class FolderPermissionService {
  constructor(private readonly store: FolderStore) {}

  async updateMemberRole(
    actor: Actor,
    folderId: string,
    targetUserId: string,
    newRole: Role
  ): Promise<Folder> {
    return this.store.updateFolder(folderId, (folder) => {
      if (!folder || actor.orgId !== folder.orgId) {
        throw new Error("Folder not found");
      }
      if (
        !hasRoleAtLeast(actor, "admin") ||
        (Object.hasOwn(folder.members, targetUserId) &&
          !hasRoleAtLeast(actor, folder.members[targetUserId]))
      ) {
        throw new Error("Forbidden");
      }
      return { ...folder, members: { ...folder.members, [targetUserId]: newRole } };
    });
  }
}
